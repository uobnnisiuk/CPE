"""Held-out behavior of the scalar instrument. No inputs derived from exam answers."""
from itertools import product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from cpe.studio import lab_worker
from cross_candidates181 import patterns, plans
from studio_evidence import snapshot


# Source-based rectangles in order interface order. Only the diagnostic uses them.
BOXES = {"h2":((2,10),(9,17),(24,25)), "g2":((11,20),)*3,
         "g3":((1,6),(1,6),(0,10))}


def evaluate(path, private):
    rows = decode(read(path))
    output = {}
    for name,key,order,msg,_ in plans(True):
        fields = order["fields"]
        response, = [e["details"]["response"]["text"] for e in rows[name]["events"]
                     if e["event"]=="Inference"]
        source = msg["start"]+response
        first,second,third = [list(range(a,b+1)) for a,b in BOXES[key]]
        # Append a separate caller. Keep the measured function byte-for-byte.
        batch = ("def batch(xs):\n    results = []\n    for b in "+str(second)+
                 ":\n        for c in "+str(third)+":\n            results.append("
                 "probe([xs[0],b,c]))\n    return results\n")
        predictions = {}
        for a in first:
            result = lab_worker.run({"probe.py":source,"batch.py":batch},"batch",[a],trace=False)
            values = result.get("value")
            if not result["ok"] or type(values) is not list:
                continue
            for (b,c),v in zip(product(second,third),values,strict=True):
                if type(v) is bool:
                    predictions[a,b,c] = v
        record = dict(count=len(first)*len(second)*len(third),observed=len(predictions),
                      supported=sum(predictions.values()))
        if private:
            era = "e180" if key=="h2" else "e179"
            tests = snapshot(private/era/"exam",decode(read(Path("records")/era/"results.json"))["criteria"])
            valid = {tuple(item[k] for k in fields) for item in decode(tests[key+".exam.json"])}
            require(valid.issubset(product(first,second,third)),"partial domain")
            seen = {tuple(r[k] for k in fields) for _,_,xs in patterns(key) for r in xs.values()}
            record.update(false_positive=sum(v and pt not in valid for pt,v in predictions.items()),
                          false_negative=sum(not v and pt in valid for pt,v in predictions.items()),
                          unseen_error=sum((v!=(pt in valid)) and pt not in seen
                                           for pt,v in predictions.items()))
        output[name] = record
    return output


if __name__=="__main__":
    args = list(map(Path,sys.argv[1:]))
    sys.stdout.buffer.write(encode(evaluate(args[0],args[1] if len(args)>1 else None)))
