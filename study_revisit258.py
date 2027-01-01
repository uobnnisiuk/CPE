"""Known orders. Bind cached answers only to identical actual model requests."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import runtime
from cpe.studio.lineage import Lineage
from study_preservation229 import describe,receipts,replay
from study_workshop import ordered


def revisit(exams=None):
    rows = {}
    for era,control,test in (("e251","retune","linkwork"),("e255","pairwork","adaptwork"),
                             ("e257","pairwork","adaptwork")):
        root = Path("records")/era
        for key in ("q1","q2"):
            for b in "ab":
                baseline,mode = "base"+control+b,"base"+test+b
                order,stored,calls = receipts(root,baseline,key)
                raw = read(Path("examples")/era/(key+".json"))
                require(order==decode(raw) and runtime.allocation(baseline)==runtime.allocation(mode)
                        and runtime.adapter(baseline).profile==runtime.adapter(mode).profile,"conditions")
                book,before = replay(raw,baseline,calls)
                require(stored==book,"baseline changed")
                archived = None
                requests = list(calls)
                if era=="e257" and key=="q1":
                    diag = decode(read(root/"contrast.json"))["use"+b]
                    item, = [e["details"] for e in diag["trial"]["events"] if e["event"]=="Inference"]
                    require(len(calls)==5 and item["node"]=="diagnostic" and item["maximum"]==900
                            and item["device"]==calls[4]["device"] and item["seed"]==calls[4]["seed"]
                            and item["state"]=="ok","different opportunity")
                    archived = dict(identity=version(item),message=version(item["message"]),
                                    originally=item["node"],slot=5)
                    # Rebind the operation name and ledger ordinal, never model input or response.
                    requests[4] = dict(item,node="retry",number=5)
                changed,trace = replay(raw,mode,requests)
                if archived:
                    require(changed["current"]==diag["trial"]["product"] and not trace["omitted"],
                            "contrast drift")
                else:
                    require(book["current"]==changed["current"] and trace["matched"]==before["matched"],
                            "unmeasured change")
                label = "/".join([era,key,b])
                if exams:
                    from studio_evidence import snapshot
                    from study_movement153 import outcomes
                    bank = snapshot(exams/era/"exam",decode(read(root/"results.json"))["criteria"])
                    cases = decode(bank[key+".exam.json"])
                    def score(source):
                        hits = outcomes(order,source,cases)
                        return len(hits) if hits is not None else None
                    rows[label] = dict(original=score(book["current"]),new=score(changed["current"]))
                else:
                    graph = Lineage(**changed["trial_graph"])
                    rows[label] = dict(original=describe(book),terminal=describe(changed),
                          before=before,after=trace,archived=archived,
                          reviews=[n["value"] for n in ordered(graph) if n["kind"]=="duty-review"])
    return rows


if __name__=="__main__":
    rows = revisit()
    if sys.argv[1:]:
        require(rows==decode(read(Path("records/e258/revisit.json"))),"drift")
        rows = revisit(Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(rows))
