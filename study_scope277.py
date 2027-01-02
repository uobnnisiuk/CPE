"""Assisted post-mortem on one sealed commission. No request, policy or dispatch."""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read,require,version
from cpe.studio import linked_worker
from studio_evidence import snapshot
from study_movement153 import outcomes
from study_outcome import receipts

SOURCE = Path("records/e277")
PREPARE = """    for offset in range(len(xs)):
        if xs[offset] == 1:
            xs = xs[offset:] + xs[:offset]
            break
"""


def diagnose(exam=None):
    order,book,_ = receipts(SOURCE,"baseretunea","q1")
    old = book["current"]
    require(book["attempts"][0]["text"]==old,"wrong version")
    names = [a["name"] for a in order["api"]]
    require(names==["dark_stretches","check_lamps"],"specific known order only")
    specs = [dict(name=a["name"],args=["xs"],uses=[],tests=a["tests"]) for a in order["api"]]
    if exam:
        require(read(SOURCE/"scope.json")==encode(diagnose()),"changed diagnosis")
        pins = decode(read(SOURCE/"results.json"))["criteria"]
        tests = decode(snapshot(exam,pins)["q1.exam.json"])
    report = {}
    for label,targets in [("original",[]),("lengths only",names[:1]),("both",names)]:
        source = old
        for name in targets:
            head = f"def {name}(xs):\n"
            require(source.count(head)==1,"function")
            source = source.replace(head,head+PREPARE)
        check = linked_worker.inspect(source,specs,observe=True)
        require(check["checked"]==8,"failed observation")
        if exam:
            hits = outcomes(order,source,tests)
            require(hits is not None and all(len(tests[k])==24 for k in names),"unmeasured")
            report[label] = [sum(i*24<j<=(i+1)*24 for j in hits) for i in range(2)]
        else:
            report[label] = dict(body=version(source),changed=targets,check=check)
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(encode(diagnose(*map(Path,sys.argv[1:]))))
