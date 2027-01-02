"""Post-seal comparisons only. No grading or production decisions."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import desk, scope, tables
from study_outcome import receipts
from study_review282 import summarize


def signature(c):
    return version({k:c[k] for k in ("node","seed","maximum","device","message","response")})


def preserved():
    """Replay only the matching argument stage. Never assume a new response."""
    order, book, calls = receipts(Path("records/e288"), "measures", "q1")
    n = 0
    def replay(action, role, message, limit):
        nonlocal n
        c = calls[n]
        require(role=="L1" and (action,message,limit)==(c["node"],c["message"],c["maximum"]),
                "different request")
        n += 1
        return c["response"]["text"]
    args = desk.briefing(order), "runs", tables.catalog(order)["runs"]
    plan = scope.commission(*args, replay)
    require(n==2 and scope.classify(*args,plan,replay)==plan and n==2, "different allocation")
    data = book["workspace"]["observations"]["m1"]["data"]
    require(data["program"]==plan[1] and data["hypothesis"]==plan[0], "different measurement")
    return dict(calls=n, measurement=version(data), new_requests=0)


def inspect(era):
    record = {}
    prefixes = []
    setups = {}
    for series in dict.fromkeys(("e286","e289",era)):
        root = Path("records")/series
        reg = decode(read(root/"results.json"))
        row = reg["arms"]["measures"]["q2"]
        order, book, calls = receipts(root,"measures","q2")
        require(order == decode(read(Path("examples/e286/q2.json"))) and
                reg["criteria"]["q2.exam.md"]==decode(read(Path("examples/e286/criteria.json")))["q2.exam.md"],
                "changed cohort")
        signals = summarize(root,"measures","q2",row,setups)
        prefixes.append(list(map(signature,calls[:2])))
        records = tables.catalog(order)["runs"]
        require(records["columns"]==["order_id","route","shipped71","shipped83","calls71","calls83"],
                "wrong source")
        grouped = {}
        for name,route,x,y,a,b in records["rows"]:
            entry = grouped.setdefault(route,dict(both=0,one=0,neither=0,total=0))
            entry[("neither","one","both")[x+y]] += 1
            entry["total"] += a+b
        signals["groups"] = grouped
        if book:
            csv = decode(book["current"].encode())["table.csv"]
            header, *body = tables.parse(csv)
            expected = {r:[g["both"],g["total"]] for r,g in grouped.items()}
            signals["reported"] = body
            signals["table_matches"] = (header==["route","stable_orders","calls"] and
                len(body)==len(expected) and all(expected.get(r[0])==list(map(int,r[1:])) for r in body)
                and set(expected)=={r[0] for r in body})
            if row["file"]:
                folder = root/"products/measures/q2/runs/dispatch"
                packet = read(folder/"packet.json")
                require(signals["table_matches"] and csv.encode()==read(folder/"table.csv")
                        and packet==book["current"].encode() and
                        digest(packet)==row["grades"]["current"]["product"],"changed release")
                leader = max(expected, key=lambda k:(expected[k][0], -expected[k][1]))
                require(list(expected.values()).count(expected[leader])==1,"ambiguous")
                signals["use"] = dict(route=leader, packet=digest(packet))
        record[series] = signals
    return dict(runs=record, same_first_two=len(set(map(tuple,prefixes)))==1 and len(prefixes[0])==2,
                load_control=preserved())


if __name__=="__main__":
    sys.stdout.buffer.write(encode(inspect(sys.argv[1])))
