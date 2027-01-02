"""Known after closure. Isolate the meaning of a line count and a word number."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import linked_worker,salvage
from cpe.studio.work import content
from studio_evidence import snapshot
from study_outcome import receipts
from study_scope280 import hits,replace

ROOT = Path("records/e281")
PROBES = [[8,7],[8,8],[2,3,16],[2,8,16],[2,3],[16,8,8]]


def variants(o,book,calls):
    d = book["attempts"][0]
    require(d["plan"]["route"]=="assemble" and salvage.observed(d),"not the original assembly")
    ends,gaps = [a["name"] for a in o["api"]]
    require((ends,gaps)==("line_ends","gap_widths"),"wrong order")
    a,b = d["units"][ends],d["units"][gaps]
    # The first gap computation is overwritten. Preserve the second loop's
    # allocation, including final-line and one-word handling, verbatim.
    head = "def gap_widths(xs):\n"
    restart = "    gaps = []\n"
    require(b.startswith(head) and b.count(restart)==2,"no overwrite")
    trimmed = head+restart+b.rsplit(restart,1)[-1]
    take = "    while i < len(xs):\n        word_count = xs[i]"
    from_counts = replace(trimmed,take,"    for word_count in line_ends(xs):")
    from_endpoints = replace(trimmed,take,
                       "    for end in line_ends(xs):\n        word_count = end - i")
    fit = replace(a,"current_pos + word_len <= 16","current_pos + len(current_words) + word_len <= 16")
    def endpoints(unit,name="lines"):
        report = ("offset = 0\n    ends = []\n    for size in "+name+
                  ":\n        offset += size\n        ends.append(offset)\n    return ends")
        return replace(unit,"return "+name,report)
    # The second offer for the first role also produced a measured, rejected
    # version. Its own new-line convention is independent of the consumer.
    third = calls[2]
    ref, = [v["value"] for v in book["trial_graph"]["nodes"].values()
            if v["kind"]=="duty-result" and v["value"]["slot"]==3]
    require(ref["target"]==ends and ref["passed"] is not None and not ref["retained"],"not inspected")
    raw = third["message"]["start"]+third["response"]["text"]
    require(raw==book["trial_graph"]["nodes"][ref["source"]]["value"]["source"],"not the same duty")
    again = content(raw,dict(o,api=o["api"][:1]))
    def join(x,y):
        return x.rstrip()+"\n\n"+y
    return dict(first=d["text"],omit=join(a,trimmed),report=join(endpoints(a),trimmed),
                fit=join(fit,trimmed),fit_report=join(endpoints(fit),trimmed),
                wire_only=join(endpoints(a),from_endpoints),fit_counts=join(fit,from_counts),
                wrong_unit=join(endpoints(fit),from_counts),
                connected=join(endpoints(fit),from_endpoints),
                other_source=join(endpoints(again,"result"),from_endpoints))


def study(exam=None):
    o,book,calls = receipts(ROOT,"baseretunea","q1")
    texts = variants(o,book,calls)
    if exam:
        pins = decode(read(ROOT/"results.json"))["criteria"]
        tests = decode(snapshot(exam,pins)["q1.exam.json"])
        public = decode(read(ROOT/"scope.json"))["public"]
        require({k:v["text"] for k,v in public.items()}=={k:version(v) for k,v in texts.items()},
                "intervention drift")
        return hits(o,texts,tests)
    cases = {a["name"]:a["tests"] for a in o["api"]}
    public = hits(o,texts,cases)
    observed = {k:linked_worker.sample(t,dict(names=list(cases),probes=PROBES)) for k,t in texts.items()}
    require(all(observed.values()),"unobserved variant")
    return dict(public=public,inputs=PROBES,actual=observed)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(*map(Path,sys.argv[1:]))))
