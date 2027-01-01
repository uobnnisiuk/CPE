"""Post-seal, separate consistent accounting from a correct assignment."""
from pathlib import Path
import sys

from cpe.plant import decode,digest,encode,read,require,version
from study_outcome import receipts
from study_unit257 import probe

ROOT = Path("records/e259")


def products():
    order,book,_ = receipts(ROOT,"baselinkworkb","q2")
    joint = receipts(ROOT,"basepairworkb","q2")[1]["current"]
    linked, = [n["value"] for n in book["trial_graph"]["nodes"].values()
               if n["kind"]=="duty-link"]
    original = book["attempts"][0]
    final = book["current"]
    require(not linked["install"] and original["plan"]["route"]=="assemble"
            and final==receipts(ROOT,"baseretuneb","q2")[1]["current"]
            and joint==receipts(ROOT,"baseadaptworkb","q2")[1]["current"],"receipt changed")
    return order,dict(joint=joint,proposal=linked["product"],assembled=original["text"],shipped=final)


def public():
    order,items = products()
    # Two tied offers for the same shift, then the same sole volunteer twice.
    inputs = [["AB"],["BA"],["A","A"]]
    expected = [(["A"],[0,1,0]),(["A"],[0,1,0]),(["A","A"],[0,0,0])]
    rows = {}
    for name,body in items.items():
        checks = []
        for xs,(duty,standby) in zip(inputs,expected):
            # The second run below measures the actual output on a discrepancy.
            # Its value is never used as a requirement or for acceptance.
            check = probe(order,body,[(xs,duty,standby)])
            require(check["checked"]==2,"missing observation")
            if check["verdict"]!="Pass":
                if xs==["BA"]:
                    duty,standby = ["B"],[1,0,0]
                elif xs==["A","A"]:
                    standby = [1,0,0]
                require(probe(order,body,[(xs,duty,standby)])["verdict"]=="Pass",
                        "unconfirmed observation")
            balances = [duty.count(c)+s==sum(c in x for x in xs)
                        for c,s in zip("ABC",standby)]
            checks.append(dict(input=xs,assignment=duty,standby=standby,
                               conserved=all(balances),correct=check["verdict"]=="Pass"))
        rows[name] = dict(source=version(body),checks=checks,invariant=all(
            checks[0][k]==checks[1][k] for k in ("assignment","standby")))
    return rows


def paired(path):
    from runpy import run_path
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    order,items = products()
    bank = snapshot(path,decode(read(ROOT/"results.json"))["criteria"])
    cases = decode(bank["q2.exam.json"])
    program = path.parent/"audit/intake.py"
    require(digest(read(program))=="2e4a86f27766c3448602b4e38ac96417892d0c9ca232c8e27daca9b400b79906",
            "unknown verifier")
    verify = run_path(str(program))
    a,b = [api["name"] for api in order["api"]]
    # Align on the receiving report's inputs, regardless of the first battery.
    extra = []
    for r in cases[b]:
        xs = tuple(r["args"][0])
        require(verify["valid_shifts"](xs),"invalid offer")
        result = verify["shifts"](xs)
        require(result==verify["shifts_by_history"](xs) and result[1]==r["expected"],
                "different readings")
        extra.append(dict(args=r["args"],expected=result[0]))
    rows = {}
    for name,body in items.items():
        original = outcomes(order,body,cases)
        matched = outcomes(order,body,{a:extra,b:cases[b]})
        indices = set(range(1,len(extra)+1))
        first = indices-matched
        second = {i for i in indices if i+len(extra) not in matched}
        require(second=={i for i in indices if i+len(cases[a]) not in original},
                "consumer drift")
        rows[name] = dict(official_cases_passed=len(original),aligned_cases=len(indices),
                          wrong_duty_only=len(first-second),wrong_standby_only=len(second-first),
                          both_wrong=len(first&second),both_right=len(indices-first-second))
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(paired(Path(sys.argv[1])) if sys.argv[1:] else public()))
