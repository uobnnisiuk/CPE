"""After the G1 hypotheses are frozen. No model's prediction is an oracle."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import instruments
from cross_scope258 import source

ROOT = Path("records/e258")


def assess():
    reports = {}
    for variant in ("scope","omit"):
        results = decode(read(ROOT/(variant+".json")))
        for key,row in results.items():
            label = variant+"/"+key
            n = int(key[1:4])
            text = n==257
            k = "q1" if text else "q2"
            order = decode(read(Path(f"examples/e{n}/{k}.json")))
            a,b = order["api"]
            data = row["proposal"]
            xs,x,y = [decode(data[v].encode()) for v in ("xs","first","second")]
            valid = type(xs) is list and len(xs)<=12
            if text:
                # Diagnostic reading of the archived G1, not a production rule.
                from string import ascii_letters
                valid = valid and all(type(s) is str and 1<=len(s)<=32
                                      and set(s)<=set(ascii_letters+" []") for s in xs)
                if valid:
                    for s in xs:
                        depth = 0
                        for c in s:
                            depth += int(c=="[")-int(c=="]")
                            valid = valid and depth>=0
                        valid = valid and depth==0
            else:
                valid = valid and all(type(i) is int and 1<=i<=len(xs) for i in xs)
            result = dict(legal=valid)
            reports[label] = result
            if not valid:
                continue
            matches = [[r["expected"] for r in api["tests"] if r["args"]==[xs]] for api in (a,b)]
            if all(matches):
                expected = [m[0] for m in matches]
                result["basis"] = "public"
            else:
                # Only the self-request case needs a separate reading of the rules.
                require(not text and xs==list(range(1,len(xs)+1)),"unreviewed case")
                expected = [xs,[]]
                result["basis"] = "requested own booth"
            result["correct"] = [version(got)==version(want) for got,want in zip((x,y),expected)]
            apis = [dict(api,tests=[dict(args=[xs],expected=v)])
                    for api,v in zip((a,b),expected)]
            result["archive"] = instruments.incident(dict(order,api=apis),source(n,k,key[-1]))
    return reports


def propagation(path):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    order = decode(read(Path("examples/e257/q1.json")))
    bank = snapshot(path,decode(read(Path("records/e257/results.json")))["criteria"])
    cases = decode(bank["q1.exam.json"])
    a,b = [cases[t["name"]] for t in order["api"]]
    left,right = (source(257,"q1",k) for k in "ab")
    start = "def "+order["api"][1]["name"]+"(xs):"
    require(start in left and left.partition(start)[2]==right.partition(start)[2],"consumer changed")
    aligned = len(a)==len(b) and all(x["args"]==y["args"] for x,y in zip(a,b))
    # The original batteries need not have the same inputs. Obtain the
    # provider requirement on the consumer's cases from both frozen readings.
    from runpy import run_path
    from cpe.plant import digest
    program = path.parent/"audit/intake.py"
    require(digest(read(program))=="91ff73bea27576a0873aef2f7311e472e886e5dabe674cee31acefaf3aac4bdf",
            "unknown verifier")
    check = run_path(str(program))
    extra = []
    for item in b:
        xs = tuple(item["args"][0])
        require(check["valid_cards"](xs),"illegal case")
        u = check["cards"](xs)
        require(u==check["cards_by_deletion"](xs) and u[1]==item["expected"],"different readings")
        extra.append(dict(args=item["args"],expected=u[0]))
    name = order["api"][0]["name"]
    rows = dict(aligned=aligned)
    for label,body in zip("ab",(left,right)):
        passed = outcomes(order,body,cases)
        first = set(range(1,len(a)+1))
        f = first-passed
        g = {i for i in range(1,len(b)+1) if i+len(a) not in passed}
        replay = outcomes(order,body,dict(cases,**{name:extra}))
        paired = set(range(1,len(b)+1))-replay
        require({i for i in range(1,len(b)+1) if i+len(b) not in replay}==g,"changed observation")
        rows[label] = dict(first_failed=len(f),second_failed=len(g),
                           paired_first_failed=len(paired),paired_both_failed=len(paired&g))
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(propagation(Path(sys.argv[1])) if sys.argv[1:] else assess()))
