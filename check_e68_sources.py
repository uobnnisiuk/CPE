"""Post-trial accounting of the submitted tables and the extra ratio claim."""
import csv
from collections import defaultdict
from io import StringIO
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, read, require, version
from check_e66_sources import count


def rows(text):
    return list(csv.DictReader(StringIO(text)))


def product(era, mode, key):
    with ZipFile("records/"+era+"/"+mode+".zip") as z:
        require(z.read(key+"/input.json")==read(Path("examples",era,key+".json")), "changed order")
        data = decode(z.read(key+"/runs/job/g3.json"))["material"]
        return decode(data["current"].encode())


def check():
    require(read(Path("examples/e66/plan.json"))==read(Path("examples/e68/plan.json")), "different trips")
    expected = count()["recomputed"]
    item = product("e68","stress","plan")
    actual = {r["route"]:[float(v) for k,v in r.items() if k!="route"] for r in rows(item["table.csv"])}
    require(actual.keys()==expected.keys(),"routes")
    waiting, held = defaultdict(int), defaultdict(int)
    source = decode(read(Path("examples/e68x/decision.json")))
    for r in rows(source["files"]["batches.csv"]):
        waiting[r["branch"]] += int(r["waiting"])
        held[r["branch"]] += int(r["held"])
    branches = {k:[w,held[k],w-held[k]] for k,w in waiting.items()}
    ratios = {k:round(h/r,5) for k,(w,h,r) in branches.items()}
    tables, writing = {}, {}
    for mode in ("prior","stress"):
        with ZipFile("records/e68x/"+mode+".zip") as z:
            events = map(decode,z.read("decision/runs/job/events.jsonl").splitlines())
            call, = (e["details"] for e in events if e["event"]=="Inference" and e["details"]["node"]=="report")
            writing[mode] = dict(message=version(call["message"]),seed=call["seed"])
        sheet = product("e68x",mode,"decision")["table.csv"]
        records = rows(sheet)
        totals = {row["branch"]:[int(row[k]) for k in ("waiting","held","ready")] for row in records}
        tables[mode] = dict(complete=len(records)==len(branches) and totals==branches, received=totals)
    return dict(known=dict(recomputed=expected,received=actual,
                           incorrect=sorted(k for k in actual if actual[k]!=expected[k])),
                fresh=dict(recomputed=branches,held_over_ready=ratios,
                           minimum=min(ratios,key=ratios.get),tables=tables,writing=writing))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(check()))
