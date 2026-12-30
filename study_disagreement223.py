"""Post-seal only. Summarize disagreement, no private input, label or case ID exported."""
from collections import Counter
from itertools import batched
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import linked_worker
from studio_evidence import snapshot


def observations(source, name, cases, score):
    require(version(source)==score["source"],"different code")
    if score["hits"] is None:
        return None
    values = []
    for batch in batched(cases,8):
        spec = dict(names=[name],probes=[t["args"][0] for t in batch])
        rows = linked_worker.sample(source,spec)
        require(type(rows) is list and len(rows)==len(batch),"incomplete observation")
        values.extend(encode(r[name]) for r in rows)
    require(sum(v==encode(c["expected"]) for v,c in zip(values,cases,strict=True))==score["hits"],
            "disagrees with independent batch")
    return values


def compare(exam):
    roots = [Path("records/e223"),Path("records/e222")]
    reports = decode(read(roots[1]/"results.json"))
    cases = decode(snapshot(exam,reports["criteria"])["q1.exam.json"])
    sets = []
    for root,stem in zip(roots,("direct","early"),strict=True):
        session = decode(read(root/(stem+".json")))["models"]
        grades = decode(read(root/(stem+"-score.json")))["models"]
        sets.append({(n,k):observations(v["spec"],n,cases[n],grades[n][k])
                     for n,g in session.items() for k,v in g.items()})
    direct,reference = sets
    require(direct.keys()==reference.keys(),"unpaired")
    counts = {}
    for (name,key),answers in direct.items():
        predictions = reference[name,key]
        c = Counter()
        if answers is None or predictions is None:
            c["unobserved"] = len(cases[name])
        else:
            for x,y,t in zip(answers,predictions,cases[name],strict=True):
                z = encode(t["expected"])
                if x==y:
                    c["both_right" if x==z else "same_wrong"] += 1
                elif x==z:
                    c["only_direct"] += 1
                elif y==z:
                    c["only_reference"] += 1
                else:
                    c["different_wrong"] += 1
        counts.setdefault(name,{})[key] = c
    return counts


if __name__=="__main__":
    sys.stdout.buffer.write(encode(compare(Path(sys.argv[1]))))
