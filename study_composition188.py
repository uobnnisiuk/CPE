"""Post-seal only. Withdraw each additional predicate on fixed public proposals."""
from itertools import combinations, product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from cpe.studio import counterexample as ce, forward, lab_worker
from cross_contract188 import starts
from studio_evidence import snapshot
from study_outcome import receipts
from study_space186 import metrics
from study_workshop import Lineage, ordered


def matrix(code,points,names):
    # Use a flat stream of booleans and keep the same mutation guard as forward.sample.
    width = len(names)
    count = min(60,200//width)
    rows = []
    for i in range(0,len(points),count):
        chunk = points[i:i+count]
        files = forward.sample({"probe.py":code},chunk)
        files["compare_rows.py"] = files["compare_rows.py"].replace(
            "values.append(probe(point))","data = probe(point)\n        values.extend([data[k] for k in "
            +repr(names)+"])")
        out = lab_worker.run(files,"compare_rows",[],trace=False)
        flat = out.get("value")
        require(out["ok"] and len(flat)==width*len(chunk) and all(type(b) is bool for b in flat),
                "unavailable observation")
        rows.extend(dict(zip(names,flat[j:j+width],strict=True)) for j in range(0,len(flat),width))
    return rows


def assess(private):
    trials = decode(read(Path("records/e188/trial.json")))
    result = {}
    for name,era,order,_,files,grid,_,lane in starts():
        tests = snapshot(private/era/"exam",decode(read(Path("records")/era/"results.json"))["criteria"])
        key,suffix = name.split("-")
        good = {tuple(row[k] for k in order["fields"]) for row in decode(tests[key+".exam.json"])}
        call, = [e["details"] for e in trials[name]["events"] if e["event"]=="Inference"]
        source = call["message"]["start"]+call["response"]["text"]
        code = ce.program(source,files["probe.py"],"both")
        joint = decode(trials[name]["product"].encode())["report"]["joint"]
        names = sorted(joint["hits"])
        points = list(map(list,product(*grid)))
        require(len(points)<=4096,"scope")
        flags = matrix(code,points,names)
        require({k:sum(row[k] for row in flags) for k in names}==joint["hits"]
                and sum(all(row.values()) for row in flags)==joint["matched"],"changed observation")

        def evaluate(inputs,rows):
            def score(keys):
                return metrics(inputs,[all(r[k] for k in keys) for r in rows],good)
            both = score(names)
            withdraw = {k:score(set(names)-{k}) for k in names if k!="kept"}
            live = [k for k,v in withdraw.items() if v["supported"]>both["supported"]]
            pairs = [dict(withdraw=[a,b],outcome=score(set(names)-{a,b}))
                     for a,b in combinations(live,2)]
            return dict(prior=score(["kept"]),extra=score(set(names)-{"kept"}),both=both,
                        withdraw=withdraw,pairs=pairs)
        result[name] = dict(grid=evaluate(points,flags))
        if lane=="neighborhood":
            _,data,_ = receipts(Path("records")/era,"basefresh"+suffix,key)
            rows, = [n["value"]["report"]["rows"] for n in ordered(Lineage(**data["trial_graph"]))
                     if n["kind"]=="forward-choice"]
            result[name]["upstream"] = evaluate(rows,[flags[points.index(p)] for p in rows])
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(assess(Path(sys.argv[1]))))
