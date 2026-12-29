"""Post-seal supported diagnosis only. Neither code nor cases are used by the workshop."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, instruments
from study_outcome import receipts

ROOT = Path("records/e206")

# Researcher-provided upstream function for this known order only.
REFERENCE = """def board_log(xs):
    scores = [0, 0, 0, 0, 0]
    showing = 0
    report = []
    for event in xs:
        if event > 0:
            scores[event] += 1
        elif scores[-event] > 0:
            scores[-event] -= 1
        top = max(scores)
        if top == 0:
            showing = 0
        elif scores[showing] < top:
            for film in range(1, 5):
                if scores[film] == top:
                    showing = film
                    break
        report.append(showing)
    return report
"""


def matrix():
    results = {}
    for suffix in ("a","b"):
        order,book,_ = receipts(ROOT,"baseunit"+suffix,"q2")
        draft = book["attempts"][book["attempts"][-1]["selected"]-1]
        units = draft["units"]
        original = units["lead_changes"]
        old = "board_log([xs[:i+1]])"
        require(original.count(old)==1 and draft["text"]==book["current"],"unexpected baseline")
        fixed = original.replace(old,"board_log(xs[:i+1])")
        for upstream,log in (("original",units["board_log"]),("supported",REFERENCE)):
            for edge,changes in (("original",original),("flattened",fixed)):
                code = log+"\n"+changes
                check = instruments.incident(order,code)
                trace = branching.trace(order,check)
                require(check["checked"]==8 and set(trace["calls"])==set(units),"incomplete test")
                if upstream==edge=="original":
                    require(trace["conditions"]==draft["trace"]["conditions"],"response drift")
                results["-".join((suffix,upstream,edge))] = dict(
                    source=version(code),code=code,public=trace["passed"],issue=check.get("failures",[]))
    return results


def assess(path,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    plans = decode(read(path))
    require(plans==matrix(),"matrix drift")
    bank = snapshot(private/"e206/exam",decode(read(ROOT/"results.json"))["criteria"])
    cases = decode(bank["q2.exam.json"])
    order = decode(read(Path("examples/e206/q2.json")))
    def hits(row):
        accepted = outcomes(order,row["code"],cases)
        return None if accepted is None else len(accepted)
    return dict(total=sum(map(len,cases.values())),passed={k:hits(row) for k,row in plans.items()})


if __name__=="__main__":
    sys.stdout.buffer.write(encode(assess(*map(Path,sys.argv[1:])) if len(sys.argv)>1 else matrix()))
