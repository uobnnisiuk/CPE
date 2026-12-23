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


def comparison(request, files, c, db):
    """Derive the contract from the order, then rejoin the source populations in SQL."""
    require(len(request) <= 500)
    body = ''.join(request.split()).removeprefix('添付CSVから、').removesuffix('。')
    require(body.endswith('を作成してください') and body.count('別に') == 1)
    by, rest = body.removesuffix('を作成してください').split('別に')
    value, labels = rest.split('の計画実績を照合し、')
    keys = by.split('、')
    require(1 <= len(keys) <= 2 and len(set(keys + [value])) == len(keys) + 1
            and not set(keys).intersection({'順位', '計画', '実績', '差異', '照合区分'}))
    mapping = {'差異表': 'comparison.csv', '要確認一覧': 'review.csv', '概況報告': 'brief.txt'}
    wanted = sorted(mapping[s] for s in labels.split('、'))
    require(len(set(wanted)) == len(wanted) and set(files) == {'plan.csv', 'actual.csv'}
            and c == dict(kind='comparison', plan='plan.csv', actual='actual.csv',
                          groups=keys, column=value, products=wanted))

    # NULL denotes the absent side. An explicit zero is still evidence of presence.
    db.execute('CREATE TABLE entries (k TEXT, sub TEXT, p INTEGER, a INTEGER)')
    cell = r'(?:"(?:[^"\r\n]|"")*"|[^",\r\n]*)'
    record = re.compile(rf'{cell}(?:,{cell})*(?:\r\n?|\n)?')
    for name, text in files.items():
        require(type(text) is str and all(record.fullmatch(line) for line in io.StringIO(text, newline='')))
        columns = next(csv.reader(io.StringIO(text, newline=''), strict=True), [])
        require(all('別に' not in col and re.fullmatch(
            r'[a-zA-Z_一-龥ぁ-んァ-ヶ][a-zA-Z0-9_一-龥ぁ-んァ-ヶ]{0,39}', col) for col in columns))
        require(set(keys + [value]) <= set(columns))
        rows = list(table(text, set(columns)))
        require(rows)
        for row in rows:
            n = number(row[value])
            db.execute('INSERT INTO entries VALUES (?,?,?,?)', (
                row[keys[0]], row[keys[1]] if len(keys) == 2 else '',
                n if name == 'plan.csv' else None, n if name == 'actual.csv' else None))
    db.execute("""
        CREATE TABLE totals AS
        SELECT k, sub, coalesce(sum(p),0) AS planned, coalesce(sum(a),0) AS actual,
               coalesce(sum(a),0)-coalesce(sum(p),0) AS delta,
               CASE WHEN count(a)=0 THEN '計画のみ' WHEN count(p)=0 THEN '実績のみ'
                    ELSE '両方' END AS category
        FROM entries GROUP BY k, sub
    """)

    def cells(row):
        return list(row[:len(keys)]) + list(row[2:])

    header = keys + ['計画', '実績', '差異', '照合区分']
    result = {}
    if 'comparison.csv' in wanted:
        detail = db.execute('SELECT * FROM totals ORDER BY k, sub')
        result['comparison.csv'] = csv_output([header] + [cells(r) for r in detail])
    ranked = list(db.execute("""
        SELECT * FROM totals WHERE category!='両方' OR delta!=0
        ORDER BY category='両方', abs(delta) DESC, k, sub
    """))
    if 'review.csv' in wanted:
        result['review.csv'] = csv_output([['順位'] + header] +
                                         [[i] + cells(r) for i, r in enumerate(ranked, 1)])
    if 'brief.txt' in wanted:
        p, a, d, n, both, left, right = db.execute("""
            SELECT sum(planned), sum(actual), sum(delta), count(*), sum(category='両方'),
                   sum(category='計画のみ'), sum(category='実績のみ') FROM totals
        """).fetchone()
        first = 'なし'
        if ranked:
            row = ranked[0]
            key = json.dumps(row[:len(keys)], ensure_ascii=False, separators=(',', ':'))
            first = f'{key}（{row[5]}、差異 {row[4]}）'
        result['brief.txt'] = '\n'.join([
            f'{value}の計画実績照合', '集計単位 ' + by, f'計画合計 {p}', f'実績合計 {a}', f'差異合計 {d}',
            f'照合対象 {n}組（両方 {both}、計画のみ {left}、実績のみ {right}）',
            f'要確認 {len(ranked)}組', '最初の確認対象 ' + first, ''])
    return result


def selection_outputs(items, limits, key, cost, score):
    """Independent reference over reachable exact spends, including zero."""
    require(1 <= len(items) <= 128 and type(limits) is list and 1 <= len(limits) <= 5
            and all(type(b) is int and 1 <= b <= 2000 for b in limits)
            and limits == sorted(set(limits)))
    best = {0: (0, ())}
    for name in sorted(items, reverse=True):
        amount, value = items[name]
        require(type(amount) is int and amount > 0 and type(value) is int and value >= 0)
        # Snapshot before adding the item. Prepending preserves order on ties.
        for spent, (loss, names) in list(best.items()):
            total = spent + amount
            if total <= limits[-1]:
                option = loss - value, (name,) + names
                if total not in best or option < best[total]:
                    best[total] = option

    choices = [('上限', '候補', '消費量', '価値')]
    scenarios = [('上限', '選定数', '消費合計', '残枠', '価値合計', '価値増分')]
    lines = [f'{score}の最大化案', f'候補 {key}（{len(items)}件）／制約 {cost}']
    previous = 0
    for limit in limits:
        loss, used, selected = min((loss, spent, names) for spent, (loss, names) in best.items()
                                   if spent <= limit)
        value = -loss
        choices.extend((limit, k, *items[k]) for k in selected)
        scenarios.append((limit, len(selected), used, limit-used, value, value-previous))
        lines.append(f'上限 {limit}　選定 {len(selected)}件　消費 {used}　残枠 {limit-used}　'
                     f'価値 {value}（増分 {value-previous}）')
        previous = value
    lines.extend(['各上限は独立した提案です。', ''])
    return {'choices.csv': csv_output(choices), 'scenarios.csv': csv_output(scenarios),
            'decision.txt': '\n'.join(lines)}


def selection(request, files, c, db):
    """Derive the binding from the original request, independently of G1."""
    require(len(request) <= 500 and len(files) == 1)
    source, = files
    text = files[source]
    require(source.lower().endswith('.csv') and type(text) is str)
    body = ''.join(request.split()).removeprefix('添付CSVから、').removesuffix('。')
    end = 'の合計を最大化する選定案を作成してください'
    require(body.endswith(end))
    key, rest = body.removesuffix(end).split('を候補に、')
    cost, rest = rest.split('の上限')
    bounds, score = rest.split('で')
    require(re.fullmatch('[1-9][0-9]{0,3}(、[1-9][0-9]{0,3}){0,4}', bounds))
    limits = list(map(int, bounds.split('、')))
    require(type(c.get('limits')) is list and all(type(b) is int for b in c['limits'])
            and c == dict(kind='selection', csv=source, key=key, cost=cost, score=score,
                          limits=limits, products=['choices.csv', 'decision.txt', 'scenarios.csv']))
    fields = {key, cost, score}
    require(len(fields) == 3 and all('の上限' not in s and 'で' not in s for s in fields))
    cell = r'(?:"(?:[^"\r\n]|"")*"|[^",\r\n]*)'
    record = re.compile(rf'{cell}(?:,{cell})*(?:\r\n?|\n)?')
    require(all(record.fullmatch(line) for line in io.StringIO(text, newline='')))
    items = {}
    for row in table(text, fields, extra=True):
        if not items:
            require(all(re.fullmatch(r'[a-zA-Z_一-龥ぁ-んァ-ヶ][a-zA-Z0-9_一-龥ぁ-んァ-ヶー]{0,39}', col)
                        for col in row))
        require(len(items) < 128 and row[key] not in items)
        items[row[key]] = (number(row[cost]), number(row[score]))
    return selection_outputs(items, limits, key, cost, score)


def investigation(request, files, c, db):
    """Recompute all six products. Join charges to SQL totals, including zeros."""
    require(len(request) <= 500 and set(files) == {'plan.csv', 'actual.csv', 'effort.csv'})
    body = ''.join(request.split()).removeprefix('添付CSVから、').removesuffix('。')
    end = 'で調査対象の差異絶対値の合計を最大化する選定案を作成してください'
    require(body.endswith(end))
    left, right = body.removesuffix(end).split('の計画実績を照合し、')
    by, column = left.split('別に')
    keys = by.split('、')
    cost, bounds = right.split('の上限')
    require(re.fullmatch('[1-9][0-9]{0,3}(、[1-9][0-9]{0,3}){0,4}', bounds))
    limits = list(map(int, bounds.split('、')))
    require(cost not in ('差異絶対値', '照合キー'))
    names = keys + [column, cost]
    require(1 <= len(keys) <= 2 and len(set(names)) == len(names)
            and all('の上限' not in name and 'で' not in name for name in names))
    reports = ['brief.txt', 'comparison.csv', 'review.csv']
    expected = sorted(reports + ['choices.csv', 'decision.txt', 'scenarios.csv'])
    require(type(c.get('limits')) is list and all(type(n) is int for n in c['limits'])
            and c == dict(kind='investigation', plan='plan.csv', actual='actual.csv',
                          effort='effort.csv', groups=keys, column=column, cost=cost,
                          limits=limits, products=expected))

    pair = {k: files[k] for k in ('plan.csv', 'actual.csv')}
    order = f'添付CSVから、{left}の計画実績を照合し、差異表、要確認一覧、概況報告を作成してください'
    sub = dict(kind='comparison', plan='plan.csv', actual='actual.csv',
               groups=keys, column=column, products=reports)
    result = comparison(order, pair, sub, db)
    count, = db.execute('SELECT count(*) FROM totals').fetchone()
    require(1 <= count <= 128)

    text = files['effort.csv']
    cell = r'(?:"(?:[^"\r\n]|"")*"|[^",\r\n]*)'
    record = re.compile(rf'{cell}(?:,{cell})*(?:\r\n?|\n)?')
    require(type(text) is str and all(record.fullmatch(line) for line in io.StringIO(text, newline='')))
    db.execute('CREATE TABLE effort (k TEXT, sub TEXT, charge INTEGER CHECK(charge > 0),'
               ' PRIMARY KEY(k, sub))')
    for row in table(text, set(keys + [cost]), extra=True):
        require(all('別に' not in name and re.fullmatch(
            r'[a-zA-Z_一-龥ぁ-んァ-ヶ][a-zA-Z0-9_一-龥ぁ-んァ-ヶ]{0,39}', name) for name in row))
        db.execute('INSERT INTO effort VALUES (?,?,?)', (
            row[keys[0]], row[keys[1]] if len(keys) == 2 else '', number(row[cost])))
    items = {}
    for row in db.execute('SELECT k, sub, charge, abs(delta) FROM totals JOIN effort USING(k, sub)'):
        label = json.dumps(row[:len(keys)], ensure_ascii=False, separators=(',', ':'))
        items[label] = row[2:]
    require(len(items) == count == db.execute('SELECT count(*) FROM effort').fetchone()[0])
    result.update(selection_outputs(items, limits, '照合キー', cost, '差異絶対値'))
    return result


CHECKS = {'maintenance': maintenance, 'group_sum': grouped, 'metrics': metrics,
          'comparison': comparison, 'selection': selection, 'investigation': investigation}


def inspect(request, files, contract, products):
    require(isinstance(request, str) and request.strip() and isinstance(files, dict))
    require(isinstance(contract, dict) and isinstance(contract['products'], list))
    with contextlib.closing(sqlite3.connect(':memory:')) as db:
        db.execute('PRAGMA foreign_keys = ON')
        if (''.join(request.split()).startswith('添付CSVから、')
                and ('group' in contract or len(contract.get('groups', [])) == 1)):
            for data in files.values():
                header = next(csv.reader(io.StringIO(data), strict=True), [])
                require('添付CSVから' not in header)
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
