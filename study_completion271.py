"""Frozen post-seal measurements for the two ways to conclude standalone work."""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read,require
from check_duties251 import tracked
from study_duties251 import report
from study_flow270 import comparison
from study_outcome import receipts
from study_route270 import opportunity

STYLES = ("baseunit","basealone","basereclaim","basepairwork","baseretune","baseviable")


def audit(root,exam=None):
    data = decode(read(root/"results.json"))
    if exam:
        from studio_evidence import snapshot
        bank = snapshot(exam,data["criteria"])
    rows = {}
    for b in "ab":
        mode,control = "baseviable"+b,"baseretune"+b
        rows[mode] = {}
        for key in data["arms"][mode]:
            order,new,second = receipts(root,mode,key)
            other,old,first = receipts(root,control,key)
            require(other==order,"different request")
            tests = decode(bank[key+".exam.json"]) if exam else None
            row = comparison(order,old,first,new,second)
            for side,arm in (("before",control),("after",mode)):
                pieces = tracked(root,arm,key,tests)
                for s,t in zip(row[side]["roles"],pieces["roles"],strict=True):
                    require(s["slot"]==t["slot"] and s["name"]==t["target"] and
                            s["passed"]==t["public"] and s["taken"]==t["kept"],"different duty")
                    if exam:
                        s["independent"] = t["independent"]
                row[side]["delivered"] = bool(data["arms"][arm][key]["file"])
                if side=="before":
                    row["expected"] = opportunity(pieces["roles"])
            expected = row["expected"]
            actual = row["after"]["review"]
            row["matched"] = (bool(expected)==bool(actual) and
                (not expected or (row["common"]==expected["slot"]-1 and
                 all(expected[k]==actual[k] for k in expected))))
            row["direct"] = [m for m in STYLES[:4] if data["arms"][m+b][key]["file"]
                            and len(receipts(root,m+b,key)[2])==1]
            rows[mode][key] = row
    return rows


if __name__=="__main__":
    action,*args = sys.argv[1:]
    require(action in ("report","audit"),"action")
    paths = list(map(Path,args))
    sys.stdout.buffer.write(encode(audit(*paths) if action=="audit" else report(*paths,styles=STYLES)))
