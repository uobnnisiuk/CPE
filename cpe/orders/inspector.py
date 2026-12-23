"""Read-only acceptance instrument. No planner, producer, or model imports."""
import contextlib
import csv
from datetime import date
import io
import json
import re
import sqlite3
import sys


def require(condition):
    if not condition:
        raise ValueError('invalid reference or contract')


def unique(pairs):
    out = dict(pairs)
    require(len(out) == len(pairs))
    return out


def printable(s):
    return 1 <= len(s) <= 100 and s.isprintable() and s.strip() == s and s[0] not in "=+-@"


def table(text, columns, *, extra=False):
    reader = csv.reader(io.StringIO(text, newline=''), strict=True)
    header = next(reader, [])
    require(header and len(header) == len(set(header)) and all(map(printable, header)))
    require(columns <= set(header) if extra else columns == set(header))
    for i, row in enumerate(reader):
        require(len(row) == len(header) and i < 1000 and all(map(printable, row)))
        yield dict(zip(header, row, strict=True))


def number(s):
    require(re.fullmatch(r'[0-9]{1,9}', s))
    return int(s)


def csv_output(rows):
    output = io.StringIO(newline='')
    csv.writer(output, lineterminator='\n').writerows(rows)
    return output.getvalue()


def maintenance(request, files, c, db):
    require(c.keys() == {'kind', 'master', 'events', 'products', 'date', 'high', 'spec'})
    require(len({c['master'], c['events'], c['spec']}) == len(files) == 3)
    spec = files[c['spec']]
    require(date.fromisoformat(c['date']).isoformat() == c['date'])
    require(type(c['high']) is int and c['high'] > 0)
    require(set(re.findall(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', spec + '\n' + request)) == {c['date']})
    limits = re.findall(r'([0-9]+)\s*分以上[^。\n]*?HIGH', spec + '\n' + request)
    require([int(v) for v in limits] == [c['high']])
    ranges = re.findall(r'([0-9]+)\s*[〜～~-]\s*([0-9]+)\s*分[^。\n]*?NORMAL', spec)
    require(len(ranges) == 1 and tuple(map(int, ranges[0])) == (1, c['high'] - 1))
    require(re.search(r'(?<![0-9])0\s*分(?:なら|は)[\s\x60]*NONE', spec))
    names = set(re.findall(r'(?<![\w.-])(?:report\.md|summary\.json|work_orders\.csv)(?![\w.-])',
                           spec, re.ASCII))
    require(names and set(c['products']) == names and len(c['products']) == len(names))
    wanted = {'report.md': '日報', 'work_orders.csv': '作業票', 'summary.json': '停止集計'}
    require(names == {n for n, word in wanted.items() if word in request or n in request})

    db.execute('CREATE TABLE equipment (id TEXT PRIMARY KEY, name TEXT NOT NULL)')
    db.execute('CREATE TABLE event (id TEXT PRIMARY KEY, unit TEXT REFERENCES equipment, '
               'kind TEXT NOT NULL, minutes INTEGER NOT NULL)')
    for r in table(files[c['master']], {'equipment_id', 'name'}):
        require(re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]*', r['equipment_id']))
        require(not re.search(r'[|\x60<>\\*_\[\]]', r['name']))
        db.execute('INSERT INTO equipment VALUES (?, ?)', (r['equipment_id'], r['name']))
    cols = {'event_id', 'equipment_id', 'kind', 'duration_min'}
    for r in table(files[c['events']], cols):
        require(re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]*', r['event_id']))
        require(r['kind'] in {'planned', 'unplanned'})
        db.execute('INSERT INTO event VALUES (?, ?, ?, ?)',
                   (r['event_id'], r['equipment_id'], r['kind'], number(r['duration_min'])))

    rows = list(db.execute("""
        SELECT a.id, a.name, count(b.id), coalesce(sum(b.minutes),0)
        FROM equipment a LEFT JOIN event b ON b.unit = a.id AND b.kind = 'unplanned'
        GROUP BY a.id ORDER BY a.id
    """))
    require(rows)
    count = sum(r[2] for r in rows)
    minutes = sum(r[3] for r in rows)
    units, orders = [], []
    report = [
        f"# 設備保全日報｜{c['date']}", '',
        f'突発停止は全体で **{count}件・{minutes}分**。計画停止は集計対象外です。', '',
        '## 設備別の突発停止', '',
        '| 設備ID | 設備名 | 件数 | 停止時間（分） | 優先度 |',
        '|---|---|---:|---:|---|',
    ]
    for key, name, n, total in rows:
        level = 'NONE' if total == 0 else 'NORMAL' if total < c['high'] else 'HIGH'
        units.append(dict(equipment_id=key, unplanned_count=n,
                          unplanned_minutes=total, priority=level))
        report.append(f'| {key} | {name} | {n} | {total} | {level} |')
        if total:
            orders.append((-total, key, name, level))

    summary = dict(date=c['date'], equipment=units, total_unplanned_count=count,
                   total_unplanned_minutes=minutes)
    report.extend(['', '## 保全作業票', ''])
    if orders:
        report.extend(['| 順位 | 設備ID | 設備名 | 優先度 |', '|---:|---|---|---|'])
    else:
        report.append('対象なし')
    action = '停止記録と発生時の状況を確認し、原因候補を調査してください。'
    work = [('equipment_id', 'priority', 'action')]
    # Every HIGH has strictly more minutes than any NORMAL.
    for i, (_, key, name, level) in enumerate(sorted(orders), 1):
        report.append(f'| {i} | {key} | {name} | {level} |')
        work.append((key, level, action))
    report.extend(['', '停止時間だけでは原因を確定できません。' + action, ''])
    return {'summary.json': summary, 'work_orders.csv': csv_output(work),
            'report.md': '\n'.join(report)}


def grouped(request, files, c, db):
    require(c.keys() == {'kind', 'csv', 'group', 'value', 'products'})
    require(c['products'] == ['totals.csv'] and len(files) == 1)
    group, value = c['group'], c['value']
    require(group != value and group != 'total')
    require(re.search(re.escape(group) + r'(?:別|ごと)に' + re.escape(value) + '(?:の|を)?合計',
                      re.sub(r'\s', '', request)))
    db.execute('CREATE TABLE source (label TEXT, value INTEGER)')
    for r in table(files[c['csv']], {group, value}, extra=True):
        db.execute('INSERT INTO source VALUES (?, ?)', (r[group], number(r[value])))
    result = list(db.execute('SELECT label, sum(value) FROM source GROUP BY label ORDER BY label'))
    require(result)
    return {'totals.csv': csv_output([(group, 'total'), *result])}


def metrics(request, files, c, db):
    """Bind the entire request independently, then aggregate the original rows in SQL."""
    require(c.keys() == {'kind', 'csv', 'groups', 'metrics', 'products'})
    require(c['products'] == ['metrics.csv'] and set(files) == {c['csv']}
            and c['csv'].lower().endswith('.csv'))
    keys, terms = c['groups'], c['metrics']
    require(type(keys) is list and 1 <= len(keys) <= 2 and len(set(keys)) == len(keys))
    require(type(terms) is list and 1 <= len(terms) <= 8)
    text = files[c['csv']]
    names = next(csv.reader(io.StringIO(text, newline=''), strict=True), [])
    require(all('別に' not in s and re.fullmatch(
        r'[a-zA-Z_一-龥ぁ-んァ-ヶ][a-zA-Z0-9_一-龥ぁ-んァ-ヶ]{0,39}', s) for s in names))
    require(set(keys) <= set(names))
    suffixes = {'count': '件数', 'distinct': 'の種類数', 'sum': 'の合計',
                'min': 'の最小値', 'max': 'の最大値', 'ties': 'の最大値の件数'}
    labels = []
    for term in terms:
        require(type(term) is dict and term.keys() == {'op', 'column'})
        op, column = term['op'], term['column']
        require(op in suffixes and (column == '' if op == 'count' else column in names))
        labels.append(column + suffixes[op])
    require(len(set(keys + labels)) == len(keys) + len(labels))
    require(not (len(keys) == len(terms) == 1 and terms[0]['op'] == 'sum'))
    body = ''.join(request.split()).removeprefix('添付CSVから、').removesuffix('。')
    require(body.count('別に') == 1 and
            body == '、'.join(keys) + '別に' + '、'.join(labels) + 'を集計してください')

    rows = list(table(text, set(names)))
    require(rows)
    # User-supplied names and values never become SQL syntax. Preserve the
    # original strings for distinct counts, including leading zeros.
    db.execute('CREATE TABLE samples (a TEXT, b TEXT, raw TEXT, n INTEGER)')
    aggregates = {'count': 'count(*)', 'distinct': 'count(distinct raw)',
                  'min': 'min(n)', 'max': 'max(n)', 'sum': 'sum(n)'}
    columns = []
    for term in terms:
        op, col = term['op'], term['column']
        db.execute('DELETE FROM samples')
        db.executemany('INSERT INTO samples VALUES (?,?,?,?)', (
            (r[keys[0]], r[keys[1]] if len(keys) == 2 else '', r.get(col),
             number(r[col]) if op not in ('count', 'distinct') else None)
            for r in rows))
        if op == 'ties':
            query = """WITH peaks AS (SELECT a,b,max(n) AS n FROM samples GROUP BY a,b)
                       SELECT a,b,count(*) FROM samples JOIN peaks USING(a,b,n) GROUP BY a,b"""
        else:
            query = 'SELECT a,b,' + aggregates[op] + ' FROM samples GROUP BY a,b'
        columns.append({(a, b): value for a, b, value in db.execute(query)})
    groups = sorted(columns[0])
    require(all(sorted(column) == groups for column in columns))
    result = [list(key[:len(keys)]) + [column[key] for column in columns] for key in groups]
    return {'metrics.csv': csv_output([keys + labels, *result])}


CHECKS = {'maintenance': maintenance, 'group_sum': grouped, 'metrics': metrics}


def inspect(request, files, contract, products):
    require(isinstance(request, str) and request.strip() and isinstance(files, dict))
    require(isinstance(contract, dict) and isinstance(contract['products'], list))
    with contextlib.closing(sqlite3.connect(':memory:')) as db:
        db.execute('PRAGMA foreign_keys = ON')
        expected = CHECKS[contract['kind']](request, files, contract, db)
    if not isinstance(products, dict) or set(products) != set(contract['products']):
        return dict(verdict='Fail', errors=['product set'], checked=[])

    errors, checked = [], []
    for name in contract['products']:
        candidate = products[name]
        checked.append(name)
        valid = isinstance(candidate, str)
        if valid and name.endswith('.json'):
            try:
                data = json.loads(candidate, object_pairs_hook=unique)
                # JSON canonical comparison distinguishes true, 1 and 1.0.
                valid = json.dumps(data, sort_keys=True, allow_nan=False) == json.dumps(
                    expected[name], sort_keys=True)
            except (ValueError, RecursionError):
                valid = False
        else:
            valid = valid and candidate == expected[name]
        if not valid:
            errors.append('mismatch ' + name)
    return dict(verdict='Fail' if errors else 'Pass', errors=errors, checked=checked)


def main():
    try:
        payload = json.loads(sys.stdin.buffer.read().decode('utf-8'), object_pairs_hook=unique)
        require(isinstance(payload, dict))
        require(payload.keys() == {'request', 'files', 'contract', 'products'})
        result = inspect(**payload)
    except (ValueError, LookupError, TypeError, RecursionError, sqlite3.Error, csv.Error):
        result = dict(verdict='Inconclusive', errors=['request or reference'], checked=[])
    print(json.dumps(result, allow_nan=False))


if __name__ == '__main__':
    main()
