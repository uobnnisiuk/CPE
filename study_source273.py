"""Post-seal audit of the earlier public observations and the version actually used."""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read,require
from cpe.studio import runtime
from study_duties251 import report
from study_outcome import receipts
from study_use272 import use,score

STYLES = ("baseunit","basealone","basereclaim","basepairwork","baseretune","baseanchor")


def audit(root,exam=None):
    results = decode(read(root/"results.json"))
    if exam:
        from studio_evidence import snapshot
        bank = snapshot(exam,results["criteria"])
    rows = {}
    for b in "ab":
        new_mode,base = "baseanchor"+b,"baseretune"+b
        require(runtime.adapter(new_mode).profile==runtime.adapter(base).profile and
                runtime.allocation(new_mode)==runtime.allocation(base),"different limits")
        rows[new_mode] = {}
        for key in results["arms"][base]:
            order,old,first = receipts(root,base,key)
            same,new,second = receipts(root,new_mode,key)
            require(order==same,"order drift")
            row = use(order,old,first,new,second)
            for m,book in ((base,old),(new_mode,new)):
                steps = book["attempts"]
                row[m] = dict(delivered=bool(results["arms"][m][key]["file"]),
                    first=steps[0]["plan"],observed=bool(steps[0]["units"]),
                    recovered=[d["number"] for d in steps if d["plan"]["route"]=="reclaim"],
                    retained=steps[-1]["selected"])
                if exam:
                    row[m].update(score(order,book,decode(bank[key+".exam.json"])))
            rows[new_mode][key] = row
    return rows


if __name__=="__main__":
    action,*args = sys.argv[1:]
    require(action in ("report","audit"),"action")
    paths = list(map(Path,args))
    sys.stdout.buffer.write(encode(audit(*paths) if action=="audit" else report(*paths,styles=STYLES)))
