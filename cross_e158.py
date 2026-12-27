"""Paired local interventions only. No new shipment or eligibility updates."""
from pathlib import Path
from types import SimpleNamespace
import sys

from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import branching,construct,runtime,workshop
from cpe.studio.instruments import compact
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts
from study_workshop import ordered


def prompt(order,draft):
    # Ask the frozen controller for its next message without generating any text.
    cell = SimpleNamespace(mode="usecurrent",inference_limits=runtime.allocation("usecurrent"),
        totals=dict(tools=0,calls=0,input_tokens=0,output_tokens=0))

    class Captured(Exception):
        pass

    def intercept(node,role,msg,limit):
        require((node,role,limit)==("retry","L1",1600),"unexpected intervention")
        raise Captured(msg)
    try:
        construct.replicate(cell,order,lambda:draft,lambda *args:None,None,intercept)
    except Captured as e:
        return e.args[0]
    raise ValueError("no transfer")


def cases():
    for era,mode in [("e155","isolateunit"),("e158","usecurrent")]:
        root = Path("records")/era
        for key in sorted(decode(read(root/"results.json"))["arms"][mode]):
            order,data,calls = receipts(root,mode,key)
            if not data:
                continue
            graph = Lineage(**data["trial_graph"])
            graph.check()
            drafts = {d["candidate"]:d for d in data["attempts"]}
            nodes = list(ordered(graph))
            retries = iter(c for c in calls if c["node"]=="retry" and c["state"]=="ok")
            for i,n in enumerate(nodes):
                if n["kind"]!="scope":
                    continue
                c = next(retries)
                v = n["value"]
                require(version(c["message"])==v["message"],"different retry")
                d = drafts[v["base"]]
                task = construct.frontier(order,d)
                if v["stalled"] or not task:
                    continue
                samples = construct.transfers(order,task)
                if not samples:
                    continue
                target = task[0]
                msg = prompt(order,d)
                text = msg["text"]
                suffix = compact(samples).replace("<|","< |")
                require(text.endswith(suffix) and v["unit"]==target,"different opportunity")
                if era=="e158":
                    require(c["message"]==msg,"different prompt")
                    msg = dict(msg,text=text[:-len(suffix)]+"[observed comparison omitted]")
                else:
                    require(text.startswith(c["message"]["text"]),"different base prompt")
                start = msg["start"]
                parts = branching.files(d["text"],d["trace"]["calls"])

                def assemble(raw,head=start,parts=parts,order=order,target=target):
                    body = raw if raw.lstrip().startswith(head.rstrip()) else head+raw
                    return content(workshop.combine(dict(units=parts),target,content(body,order)),order)

                original = drafts.get(version(nodes[i+1]))
                if original:
                    require(assemble(c["response"]["text"])==original["text"],"composition")
                yield era,key,order,msg,c["seed"],assemble,original and original["number"]
                break

    # Separate exploratory diagnosis: can the repeated refusal be made actionable?
    for era in ("e155","e158"):
        root = Path("records")/era
        for key in sorted(decode(read(root/"results.json"))["arms"]["isolateunit"]):
            order,data,calls = receipts(root,"isolateunit",key)
            if not data or any(d["screen"]["checked"] for d in data["attempts"]):
                continue
            a,b = data["attempts"][:2]
            c = calls[1]
            require(c["node"]=="retry" and c["message"]==calls[0]["message"] and
                    b["plan"]["target"]=="all","not an independent retry")
            issue = compact(a["screen"]["errors"][:1]).replace("<|","< |")
            text = c["message"]["text"]+"\nYour previous module could not run: "+issue
            text += "\nUse only supported operations. Avoid the rejected construct throughout."
            yield era,key,order,dict(c["message"],text=text),c["seed"],None,b["number"]


def run(existing=None):
    rows = {}
    for era,key,order,msg,seed,assemble,number in cases():
        label = era+"_"+key
        rows[label] = trial(encode(order),label,(msg,seed),
            None if existing is None else existing[label],record_unusable=True,
            maximum=1600,assemble=assemble)
    require(rows,"no cases")
    return rows


def analyze(rows,private=None,stored=None):
    require(run(rows)==rows,"changed replay")
    summary = {}
    for era,key,order,msg,seed,assemble,number in cases():
        label = era+"_"+key
        record = rows[label]
        summary[label] = dict(seed=seed,original=number,public=record["public"]["verdict"],
            tokens=record["input"]+record["output"],wall_ns=record["wall_ns"])
        if private:
            criteria = decode(read(Path("records")/era/"results.json"))["criteria"]
            tests = snapshot(private/era/"exam",criteria)
            verdict = evaluate(order,record["product"],decode(tests[key+".exam.json"]))
            summary[label]["technical"] = verdict["verdict"]
        else:
            summary[label]["technical"] = stored[label]["technical"]
    return summary


if __name__=="__main__":
    cmd,file,*args = sys.argv[1:]
    path = Path(file)
    if cmd=="generate":
        require(not path.exists(),"previous diagnostic")
        save_new(path,encode(run()))
    elif cmd=="grade":
        rows = decode(read(path))
        save_new(Path(args[1]),encode(dict(rows=rows,summary=analyze(rows,Path(args[0])))))
    elif cmd=="check":
        result = decode(read(path))
        summary = analyze(result["rows"],Path(args[0]) if args else None,result["summary"])
        require(result["summary"]==summary,"summary drift")
        sys.stdout.buffer.write(encode(summary))
    else:
        raise ValueError(cmd)
