"""Post-seal diagnostic, no candidates or grades supplied to the production cell."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cross_e108 import trial
from cpe.studio import factors, finite, relay
from cpe.studio.lineage import Lineage
from study_workshop import ordered
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts

ROOT = Path("records/e152")


def proposals(existing=None, *, produce=False):
    require(produce == (existing is None),"no resampling during replay")
    from textwrap import dedent, indent
    key = "x2"
    order,data,calls = receipts(ROOT,"factor",key)
    require([c["seed"] for c in calls]==list(range(71,78)) and calls[0]["node"]=="draft"
            and all(c["node"]=="relation" and c["maximum"]==1200 for c in calls[4:]),
            "unexpected prefix")
    graph = Lineage(**data["trial_graph"])
    graph.check()
    def events(kind):
        return [n["value"] for n in ordered(graph) if n["kind"]==kind]
    grid, = [v["axes"] for v in events("domains")]
    first,failed,last = events("relation-unit")
    require(first["index"]==failed["index"]==last["index"]==0 and
            len(events("partition")[0]["groups"])==1,"different partition")
    original = calls[-1]["message"]
    fresh = calls[4]["message"]
    suffix = relay.clip(failed["source"],1900)
    note = last["reason"]
    require(note.endswith(suffix) and original==dict(fresh,text=fresh["text"]+note),
            "unbound history")
    context = original["text"][:-len(suffix)]
    view = dict(original,text=context)
    # Only omit lines. Retain the truncation marker and the complete failed observation.
    def subset(comments):
        lines = [line for line in suffix.splitlines()
                 if not line.strip() or line=="[omitted]" or line.lstrip().startswith("#")==comments]
        return dict(original,text=context+"\n".join(lines))

    def project(cell,reply):
        body = reply.replace("\r\n","\n").replace("\r","\n").replace("\f"," ")
        code = original["start"]+indent(dedent(body.strip("\n")),"    ")
        result = cell.tool("L1",finite.DEVICE.spec,factors.join({0:code}),grid)
        if not result["ok"] or result["value"]["first"] is None:
            return ""
        return encode(dict(zip(order["fields"],result["value"]["first"],strict=True))).decode()

    rows = {}
    arms = (("full",original),("observation",view),("program",subset(False)),
            ("comments",subset(True)),("fresh",fresh),("direct",calls[0]["message"]))
    for arm,msg in arms:
        direct = arm=="direct"
        if not produce:
            require(isinstance(existing[key][arm],dict),"missing trial")
        rows[arm] = trial(encode(order),arm,(msg,77),existing[key][arm] if existing else None,
                          record_unusable=True,maximum=calls[0]["maximum"] if direct else 1200,
                          projection=None if direct else project)
        if not existing:
            print("closed",arm,flush=True)
    return {key:rows}


def identical(row):
    _,_,calls = receipts(ROOT,"factor","x2")
    response, = [e["details"]["response"] for e in row["events"] if e["event"]=="Inference"]
    return response["text"]==calls[-1]["response"]["text"]


def sweep(row):
    result = [e["details"]["result"] for e in row["events"] if e["event"]=="Tool"]
    if not result:
        return None
    value, = result
    return value["value"]["matched"] if value["ok"] else "unavailable"


def assess(rows,exam):
    tests = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    return {key:{name:evaluate(decode(read(Path("examples/e152")/(key+".json"))),row["product"],
                               decode(tests[key+".exam.json"])) for name,row in plans.items()}
            for key,plans in rows.items()}


if __name__=="__main__":
    cmd,path,*args = sys.argv[1:]
    path = Path(path)
    if cmd=="generate":
        require(not path.exists(),"existing file")
        save_new(path,encode(proposals(produce=True)))
    elif cmd=="grade":
        rows = decode(read(path))
        require(proposals(rows)==rows,"replay")
        save_new(Path(args[1]),encode(dict(rows=rows,grades=assess(rows,Path(args[0])))))
    elif cmd=="check":
        data = decode(read(path))
        rows = data["rows"]
        require(proposals(rows)==rows,"replay")
        if args:
            require(data["grades"]==assess(rows,Path(args[0])),"scores")
        sys.stdout.buffer.write(encode({k:{m:dict(
            matched=sweep(v),passed=data["grades"][k][m]["verdict"]=="Pass",available=bool(v["product"]),
            identical=identical(v) if m=="full" else None,tokens=v["input"]+v["output"],wall_ns=v["wall_ns"]) for m,v in a.items()}
            for k,a in rows.items()}))
    else:
        raise ValueError(cmd)
