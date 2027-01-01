"""Historical replay on previously issued orders. Keep the production phase blind."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.studio import runtime
from study_preservation229 import describe

from cpe.plant import decode,digest,encode,read,require,version
from cpe.studio.lineage import Lineage
from study_routes240 import record,receipts,replay
from study_workshop import ordered


def paired():
    for key in ("q1","q2"):
        for b in "ab":
            _,_,calls = receipts(Path("records/e253"),"basepairwork"+b,key)
            yield 253,key,b,"basepairwork"+b,calls
    saved = decode(read(Path("records/e253/preserve.json")))["pairwork"]
    yield 234,"q1","b","preserve",saved["calls"]


def study(exams=None):
    rows = {}
    for n,key,b,arm,calls in paired():
        era = f"e{n}"
        label = f"{era}/{key}/{b}"
        src = read(Path("examples")/era/(key+".json"))
        original,prior = replay(src,"basepairwork"+b,calls)
        # Post-seal verification of the control. No selection uses these data.
        root = Path("records/e253")
        if arm=="preserve":
            saved = decode(read(root/"preserve.json"))["pairwork"]
            require(saved["g1"]==version(decode(src)) and saved["terminal"]==describe(original)
                    and saved["trace"]==prior,"preservation control drift")
        else:
            archive = root/(arm+".zip")
            require(digest(read(archive))==decode(read(root/"results.json"))["archives"][arm],
                    "archive drift")
            with ZipFile(archive) as z:
                obj = decode(z.read(key+"/runs/job/objective.json"))
                require(z.read(key+"/input.json")==src and
                        obj["installation"]==runtime.adapter(arm).profile and
                        obj["limits"]==runtime.allocation(arm) and
                        obj["seed"]==runtime.OPERATING[arm][2],"control drift")
            require(receipts(root,arm,key)[1]==original,"control G3 drift")
        book,trace = replay(src,"basereceiver"+b,calls)
        require(trace["matched"]==prior["matched"][:len(trace["matched"])] and
                book["first"]==original["first"] and not prior["omitted"],"different calls")
        decisions = [node["value"] for node in ordered(Lineage(**book["trial_graph"]))
                     if node["kind"]=="handover"]
        prefix = len(original["attempts"]) if not decisions else decisions[0]["inputs"][0]
        for old,new in zip(original["attempts"][:prefix],book["attempts"][:prefix],strict=True):
            require(all(old[k]==new[k] for k in ("text","screen","selected","plan")),"different prefix")
        require(len(decisions)<=1 and (decisions or original["current"]==book["current"]),
                "unattributed change")
        if exams:
            from studio_evidence import snapshot
            from study_movement153 import outcomes
            bank = snapshot(exams/era/"exam",decode(read(Path("records")/era/"results.json"))["criteria"])
            cases = decode(bank[key+".exam.json"])
            def count(text):
                hits = outcomes(decode(src),text,cases)
                return len(hits) if hits is not None else None
            rows[label] = dict(before=count(original["current"]),after=count(book["current"]),
                               trials=[count(d["text"]) for d in book["attempts"]])
        else:
            rows[label] = dict(control=arm,original=prior,actual=trace,plans=decisions,
                               previous=digest(original["current"].encode()),
                               current=digest(book["current"].encode()),steps=[
                dict(route=d["plan"]["route"],step=d["number"],source=version(d["text"]),
                     slot=d["calls"],selected=d["selected"],passed=d["trace"]["passed"],
                     observed=d["screen"]["checked"]) for d in book["attempts"]])
    return rows


def regression():
    rows = {}
    for n,key,baseline,style in [(224,"q1","unit","receiver"),(234,"q1","reclaim","receiver"),
                                (245,"q2","reclaim","receiver"),(251,"q2","reclaim","receiver"),
                                (232,"q1","unit","reclaim"),(245,"q1","unit","reclaim")]:
        for b in ("a" if n==234 else "ab"):
            root = Path(f"records/e{n}")
            rows[f"e{n}/{key}/{b}"] = record(root,key,b,style,controls=(baseline,))
    return rows


if __name__=="__main__":
    if len(sys.argv)==1:
        result = dict(paired=study(),regression=regression())
    else:
        frozen = decode(read(Path("records/e254/receiver.json")))
        require(study()==frozen["paired"],"unsealed comparison")
        result = study(Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(result))
