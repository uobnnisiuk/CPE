"""Replay the missing observation at the very next repair, no new oracle or shipment."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, instruments, reference, workshop
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e224")


def compare(folder, prior=None):
    rows = {}
    for block in "ab":
        mode = "baseoracleprep"+block
        order,book,calls = receipts(ROOT,mode,"q1")
        base,control = book["attempts"][:2]
        call = calls[2]
        graph = Lineage(**book["trial_graph"])
        graph.check()
        node, = [r["value"] for r in graph.nodes.values() if r["kind"]=="piece-result"]
        name = node["target"]
        tests = next(a["tests"] for a in order["api"] if a["name"]==name)
        body = graph.get(node["source"])["value"]["source"]

        def observe(files,entry,xs,private):
            from cpe.studio.lab_worker import run
            return run(files,entry,xs,trace=False),None

        outcome,checked,_,witness = reference.measure(body,name,tests,observe)
        require(outcome==node["outcome"]=="contradiction" and checked==node["checked"]
                and witness==node["witness"],"unconfirmed witness")
        require(call["node"]=="retry" and call["maximum"]==1600 and control["base"]==1 and
                control["plan"]["target"]==name and calls[1]["seed"]+1==call["seed"],"slot")
        msg = call["message"].copy()
        msg["text"] += ("\nA rejected test program returned the wrong result on this public input. "
                        "Only the public requirement is authoritative. Reconsider the general "
                        "rule, without special-casing this example. Data:\n"+instruments.compact(witness))
        head = msg["start"]

        def assemble(reply):
            source = reply if reply.lstrip().startswith(head.rstrip()) else head+reply
            return content(workshop.combine(base,name,content(source,order)),order)

        path = folder/mode
        old = prior[mode] if prior is not None else decode(read(path)) if path.exists() else None
        if prior is not None:
            require(type(old) is dict and type(old["call"]) is dict,"missing call")
        recorded = trial(encode(order),mode,(msg,call["seed"]),old["call"] if old else None,
                         arm="baseunit",maximum=call["maximum"],assemble=assemble,record_unusable=True)
        row = dict(call=recorded,control=version(control["text"]),target=name,
                   changed=recorded["product"]!=control["text"],
                   control_public=control["trace"]["passed"],
                   public=branching.trace(order,recorded["public"])["passed"])
        if not old:
            save_new(path,encode(row))
            print(mode,row["changed"],row["control_public"],row["public"],flush=True)
        rows[mode] = row
    require(prior is None or encode(rows)==encode(prior),"changed fork")
    return rows


def assess(rows,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    tests = decode(snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])["q1.exam.json"])
    result = {}
    for mode,row in rows.items():
        order,book,_ = receipts(ROOT,mode,"q1")
        a = outcomes(order,book["attempts"][1]["text"],tests)
        b = outcomes(order,row["call"]["product"],tests)
        result[mode] = dict(control=len(a),trial=len(b) if b is not None else None,
                            delta=dict(lost=len(a-b),gained=len(b-a)) if b is not None else None)
    return result


if __name__=="__main__":
    action,file,*args = sys.argv[1:]
    path = Path(file)
    if action=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"witness.json",encode(compare(path)))
    else:
        require(action in ("check","assess"),"action")
        data = decode(read(path))
        require(type(data) is dict,"missing records")
        rows = compare(path.parent,data)
        sys.stdout.buffer.write(encode(assess(rows,Path(args[0])) if action=="assess" else rows))
