"""Rows from issued writing attempts, without assessment or grading data."""
from pathlib import Path
from io import StringIO
import csv
import sys

from cpe.plant import encode, decode, digest, read, require
from cpe.studio.tables import catalog
from study_feedback282 import freeze
from study_outcome import receipts

BATCHES = (164,167,171,173,175)
HEAD = ["batch","run","draft","rewrite","novel","words"]
NOTES = """# Writing runs
These historical batches used different orders and production methods.
A run combines a batch, an assignment and a method. Drafts are numbered within runs.
rewrite is 1 for the fresh route and 0 otherwise. novel is 1 for text never seen
before in that run, 0 otherwise. Text comparisons are exact. words counts tokens
separated by whitespace in the draft. It is a reading volume, not elapsed time.
"""


def logs():
    for n in BATCHES:
        root = Path("records")/f"e{n}"
        src = Path("examples")/f"e{n}"
        panel = decode(read(src/"manifest.json"))
        require(panel["modes"]==decode(read(root/"campaign.json"))["modes"],"modes")
        for ref in panel["orders"]:
            key = ref["key"]
            for mode in panel["modes"]:
                order, material, calls = receipts(root,mode,key)
                require(order==decode(read(src/(key+".json"))) and
                        digest(read(src/(key+".json")))==ref["sha256"],"source")
                drafts = material["attempts"]
                require(drafts and drafts[-1]["calls"]<=len(calls),"missing drafts")
                seen = set()
                run = f"{n}-{key}-{mode}"
                for i,d in enumerate(drafts,1):
                    t = d["text"]
                    require(d["number"]==i and d["repeat"] is (t in seen) and
                            (i==1 or drafts[i-2]["calls"]<=d["calls"]), "attempt history")
                    seen.add(t)
                    yield n,run,i,d,calls


def produce(request):
    rows = [[batch,run,n,int(d["plan"]["route"]=="fresh"),int(not d["repeat"]),
             len(d["text"].split())] for batch,run,n,d,_ in logs()]
    buf = StringIO()
    writer = csv.writer(buf,lineterminator="\n")
    writer.writerow(HEAD)
    writer.writerows(rows)
    order = dict(kind="investigation",request=request,files={"drafts.csv":buf.getvalue(),"notes.md":NOTES})
    actual = catalog(order)["drafts"]
    require(actual["columns"]==HEAD and actual["rows"]==rows and
            len({tuple(r[:3]) for r in rows})==len(rows), "lost or duplicate draft")
    return order


if __name__=="__main__":
    src = Path("examples/e291")
    if len(sys.argv)==2:
        base = Path(sys.argv[1])
        orders = dict(q1=produce((base/"request.txt").read_text().strip()))
        freeze(src,base/"exam",orders,["measures"])
        freeze(src/"baseline",base/"exam",orders,["prior","measures"])
    else:
        order = produce(decode(read(src/"q1.json"))["request"])
        for path in (src,src/"baseline"):
            require(encode(order)==read(path/"q1.json") and
                    read(path/"criteria.json")==read(src/"criteria.json"), "material drift")
