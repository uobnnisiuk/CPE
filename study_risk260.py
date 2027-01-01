"""Exposure to false alarms and a normal recovery of the no-evidence arm."""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read,require,version
from cpe.studio import instruments,salvage
from cpe.studio.work import content
from study_outcome import receipts
from cross_symmetry260 import product

ROOT = Path("records/e260")


def diagnostics():
    rows = {}
    for key,n in (("e255q2a",255),("e257q1a",257),("e259b",259)):
        tag = "pairs" if n!=259 else "freedom"
        order_id = "q1" if n==257 else "q2"
        order = decode(read(Path(f"examples/e{n}/{order_id}.json")))
        body = (product(n,order_id,"a") if n!=259 else
                receipts(Path("records/e259"),"baseretuneb","q2")[1]["current"])
        plan = decode(read(ROOT/"screen.json"))[tag]["rows"][key]["plan"]
        require(instruments.incident(order,body)["verdict"]=="Pass","different product")
        rows[key] = dict(source=version(body),screen=instruments.incident(dict(order,api=plan["api"]),body))
    records = decode(read(ROOT/"repair.json"))
    proposal = records["omitb"]["trial"]
    op,text = salvage.alternative(order,dict(text=proposal["product"],screen=proposal["public"]),True)
    separate = content(text,order)
    rows["omitb"] = dict(origin=version(proposal["product"]),operation=op,product=separate,
                         public=instruments.incident(order,separate),
                         screen=instruments.incident(dict(order,api=records["basisb"]["plan"]["api"]),separate))
    return rows


def assess(rows,private):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    scores = {}
    for key,item in rows.items():
        n = 259 if key=="omitb" else int(key[1:4])
        k = "q1" if n==257 else "q2"
        order = decode(read(Path(f"examples/e{n}/{k}.json")))
        root = Path(f"records/e{n}")
        bank = snapshot(private/f"e{n}/exam",decode(read(root/"results.json"))["criteria"])
        body = (item["product"] if key=="omitb" else product(n,k,"a") if n!=259 else
                receipts(root,"baseretuneb",k)[1]["current"])
        require(key=="omitb" or version(body)==item["source"],"wrong source")
        hits = outcomes(order,body,decode(bank[k+".exam.json"]))
        scores[key] = None if hits is None else len(hits)
    return scores


if __name__=="__main__":
    rows = diagnostics()
    sys.stdout.buffer.write(encode(assess(rows,Path(sys.argv[1])) if sys.argv[1:] else rows))
