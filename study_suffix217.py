"""Check sealed E217 edits on the already disclosed E216 diagnostic grid."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import linked_worker, branching, instruments
from study_delay217 import replay as produce
from study_outcome import receipts
from study_carry216 import verify


def study():
    root = Path("records/e217")
    variants = decode(read(root/"behavior.json"))["e216-q1-a"]["trials"][2]
    replay = decode(read(root/"replay.json"))["replay"]["a"]
    outputs = produce("a",products=True)
    order,_,_ = receipts(Path("records/e216"),"baseunita","q1")
    def units(text):
        return branching.files(text,instruments.incident(order,text)["layout"])
    ref = variants["experiment"]
    challenge = ref["challenge"]
    name,target = "daily_donations","weekly_spread"
    report = {}
    for kind,item in variants["variants"].items():
        text = item["text"]
        if kind!="always":
            n = {"original":2,"conditional":3,"installed":4}[kind]
            require(version(outputs[n])==replay["trials"][n]["source"] and
                    units(outputs[n])==units(text),"different function or replay")
            text = outputs[n]
        result, = linked_worker.sample(text,dict(names=[name,target],probes=[challenge["xs"]]))
        if kind!="always":
            require(result[name]==challenge["actual" if kind=="original" else "alternative"],"edit drift")
        report[kind] = dict(source=version(text),probe=result,
            short=verify(text,name,target),long=verify(text,name,target,extend=True))
    return report


def assess(private):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    root = Path("records/e216")
    order,_,_ = receipts(root,"baseunita","q1")
    cases = decode(snapshot(private/"e216"/"exam",decode(read(root/"results.json"))["criteria"])["q1.exam.json"])
    rows = decode(read(Path("records/e217/replay.json")))["replay"]
    results = {}
    for key,row in rows.items():
        answers = []
        for text,item in zip(produce(key,products=True),row["trials"],strict=True):
            require(version(text)==item["source"],"changed draft")
            ids = outcomes(order,text,cases)
            answers.append(len(ids) if ids is not None else None)
        results[key] = answers
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(encode(assess(Path(sys.argv[1])) if len(sys.argv)>1 else study()))
