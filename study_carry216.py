"""Post-acceptance intervention. No import by the production system."""
import ast
from itertools import batched, product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import blocks, branching, composition, instruments, linked_worker, workshop
from cpe.studio.work import content
from study_outcome import receipts

ROOT = Path("records/e216")


def variations(source):
    yield "original",source
    for node in ast.walk(ast.parse(source)):
        if isinstance(node,ast.Assign) and isinstance(node.value,ast.BinOp) and isinstance(node.value.op,ast.Sub):
            v = node.value
            lines = source.splitlines(keepends=True)
            require(v.lineno==v.end_lineno,"one-line expression")
            line = lines[v.lineno-1].encode()
            lines[v.lineno-1] = (line[:v.col_offset]+b"max(0, "+line[v.col_offset:v.end_col_offset]
                                 +b")"+line[v.end_col_offset:]).decode()
            yield str(v.lineno), "".join(lines)


def verify(text,name,target,*,extend=False):
    # Keep yesterday's loaves before today's. Count actual unsold objects by age.
    examples = []
    for start,demand in product(range(9),range(21)):
        seq = [8-start,demand,0]
        remainder = (["old"]*start + ["today"]*8)[demand:]
        target_values = [0,remainder.count("old"),remainder.count("today")]
        if extend:
            seq.append(0)
            target_values.append(8)
        examples.append((seq,target_values))
    same,following,both,delayed = 0,0,0,0
    first = None
    for group in batched(examples,8):
        actual = linked_worker.sample(text,dict(names=[name,target],probes=[seq for seq,_ in group]))
        require(actual and len(actual)==len(group),"incomplete probe")
        for (seq,ys),row in zip(group,actual,strict=True):
            values = row[name]
            require(len(values)==len(ys),"missing days")
            same += values[1]==ys[1]
            following += values[2]==ys[2]
            if extend:
                delayed += values[3]==ys[3]
            both += values==ys
            if values!=ys and first is None:
                first = dict(xs=seq,expected=ys,actual=values)
    result = dict(checked=len(examples),today=same,tomorrow=following,whole=both,first=first)
    if extend:
        result["following_day"] = delayed
    return result


def collect():
    rows = {}
    for s in "ab":
        o,b,c = receipts(ROOT,"basecompose"+s,"q1")
        other,control,baseline = receipts(ROOT,"baseunit"+s,"q1")
        require(other==o and control["current"]==b["current"]
                and [(r["message"],r["response"]) for r in c]==[(r["message"],r["response"]) for r in baseline],
                "different control")
        event, = [n["value"] for n in b["trial_graph"]["nodes"].values() if n["kind"]=="dependency-order"]
        name,target = event["provider"],event["target"]

        def inspect(text):
            screen = instruments.incident(o,text)
            trace = branching.trace(o,screen)
            return dict(text=text,screen=screen,trace=trace,units=branching.files(text,trace["calls"]))

        retained = inspect(b["current"])
        helper,body = blocks.keep_body(retained["units"][target],target,retained["units"])
        wrapped = body+f"def {target}(xs):\n    return {helper}({name}(xs))\n"
        variants = {}
        for label,source in variations(retained["units"][name]):
            d = inspect(content(workshop.combine(retained,name,source),o))
            require(d["units"][target]==retained["units"][target] and d["units"][name]==source,"drift")
            cases = {"unchanged":d, "reconnect":inspect(content(workshop.combine(d,target,wrapped),o))}
            option = composition.confirmed(o,d,target)
            if option:
                edit,proposal = option
                cases["compose"] = inspect(content(workshop.combine(d,target,proposal),o))
            for a in cases.values():
                require(a["units"][name]==source,"changed supplier")
            variants[label] = dict(probes=verify(d["text"],name,target),edit=option and option[0],
                cases={k:dict(text=v["text"],public=v["trace"]["passed"],result=v["screen"]["verdict"])
                       for k,v in cases.items()})
        require(variants["original"]["cases"]["unchanged"]["text"]==b["current"],"original")
        rows[s] = dict(parent=version(b["current"]),priority=event,variants=variants)
    return rows


def assess(rows,private):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    criteria = decode(read(ROOT/"results.json"))["criteria"]
    cases = decode(snapshot(private/"e216"/"exam",criteria)["q1.exam.json"])
    o,_,_ = receipts(ROOT,"baseunita","q1")
    def score(text):
        hits = outcomes(o,text,cases)
        if hits is None:
            return None
        result,offset = {},0
        for item in o["api"]:
            name = item["name"]
            end = offset+len(cases[name])
            result[name] = sum(offset<i<=end for i in hits)
            offset = end
        return result
    return {s:{label:{k:score(x["text"]) for k,x in v["cases"].items()}
               for label,v in row["variants"].items()} for s,row in rows.items()}


def longer(data):
    rows = {}
    for s,r in data.items():
        entry = r["priority"]
        rows[s] = {label:verify(v["cases"]["unchanged"]["text"],entry["provider"],entry["target"],extend=True)
                   for label,v in r["variants"].items()}
    return rows


if __name__=="__main__":
    data = collect()
    if len(sys.argv)>1:
        require(data==decode(read(ROOT/"carry.json")),"changed diagnostics")
        data = longer(data) if sys.argv[1]=="--extend" else assess(data,Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(data))
