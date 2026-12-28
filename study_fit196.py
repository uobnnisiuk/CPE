"""Offline E196 comparison after release replay. No private cases or live inference."""
from pathlib import Path
import sys

from cpe.plant import encode, require, version
from cpe.studio import construct, fitting, workshop
from study_outcome import receipts
import study_preparation193 as baseline
from study_workshop import Lineage, ordered


STYLES = ("unit","prep","fit")
MODES = ["base"+s+"a" for s in STYLES]+["base"+s+"b" for s in reversed(STYLES)]
PAIRS = (("unit","prep"),("unit","fit"),("prep","fit"))


def trimming(drafts,nodes):
    marks = [n for n in nodes if n["kind"]=="trimming"]
    trials = [d for d in drafts if d["plan"]["route"]=="trim"]
    require(len(marks)==len(trials)<=1,"trim coverage")
    if not marks:
        return None
    new, = trials
    require(new["number"]>1,"trim as first draft")
    source = drafts[new["number"]-2]
    mark, = marks
    candidate = next(n for n in nodes if version(n)==new["candidate"])
    require(source["screen"]==dict(verdict="Fail",checked=0,errors=["ValueError unused helper"])
            and mark["value"]==dict(source=version(source["text"]),result=version(new["text"]))
            and source["decision"] in mark["parents"]
            and version(mark) in candidate["parents"] and new["calls"]==source["calls"]
            and new["tools"]==source["tools"]+1,"unbound trim")
    return dict(source=source["number"],result=new["number"],selected=new["selected"],
                public=new["screen"]["verdict"],calls=new["calls"])


def replay(order,source,node,call,observed):
    """Reconstruct just the packet from the saved selection and public measurements."""
    rows = iter(observed.items())

    def locate(name,role,msg,limit):
        require((name,role,msg,limit)==("locate","L1",call["message"],call["maximum"]),
                "locate prompt drift")
        return call["response"]["text"]

    def observe(files,entry,xs,*,private):
        ref,r = next(rows)
        require(private and r["entry"]==entry and version(r["xs"])==version(xs)
                and r["files"]=={k:version(v) for k,v in files.items()},"measurement drift")
        return r["result"],ref

    def check(kind,value,*parents):
        require(kind==node["kind"] and value==node["value"]
                and set(parents)<=set(node["parents"]),"preparation drift")

    case = construct.frontier(order,source)
    require(case and source["screen"]["verdict"]=="Fail","missing public failure")
    note,_ = fitting.prepare(order,source,case,check,locate,observe)
    require(next(rows,None) is None,"unused measurement")
    return note


def actions(order,drafts,nodes,calls):
    def successful(name):
        return [c for c in calls if c["node"]==name and c["state"]=="ok"]

    def bound(row,call):
        return (row["message"]==version(call["message"]) and
                row["response"]==version(call["response"]["text"]))

    by_ref = {d["candidate"]:d for d in drafts}
    tests = [n for n in nodes if n["kind"]=="preparation-test"]
    scopes = [n for n in nodes if n["kind"]=="scope"]
    observed = {version(n):n["value"] for n in nodes if n["kind"]=="measurement"}
    require(not any(n["kind"]=="preparation" for n in nodes),"unconditional preparation")
    require(len(tests)==len(successful("locate"))<=1,"selection coverage")
    require(len(scopes)==len(successful("retry")),"repair coverage")
    choice, packet = None, ""
    if tests:
        node, = tests
        task = node["value"]
        source = by_ref[task["base"]]
        call, = successful("locate")
        packet = replay(order,source,node,call,observed)
        choice = dict(base=source["number"],target=task["unit"],method=task["method"],
                      observations=len(observed),observed=sum(r["result"]["ok"] for r in observed.values()),
                      packet=task["packet"],source=task["source"],used_by=None)
    else:
        require(not observed,"orphan observations")
    edits = []
    for node,call in zip(scopes,successful("retry"),strict=True):
        scope = node["value"]
        require(bound(scope,call) and scope["base"] in by_ref,"unbound repair")
        supplied = bool(tests and version(tests[0]) in node["parents"])
        if packet:
            require((packet in call["message"]["text"])==supplied,"preparation not bound to repair")
        if supplied:
            require(choice["used_by"] is None and scope["base"]==tests[0]["value"]["base"]
                    and scope["unit"]==choice["target"],
                    "changed preparation source")
            if packet:
                choice["used_by"] = call["number"]
        edits.append(dict(target=scope["unit"],base=by_ref[scope["base"]]["number"],
                          sent=scope["message"],preparation=supplied and bool(packet)))
    return dict(trim=trimming(drafts,nodes),selection=choice,edits=edits)


def binding(root,mode,key):
    if mode[4:-1] != "fit":
        return baseline.binding(root,mode,key)
    order, data, calls = receipts(root,mode,key)
    initial = dict(format="python",text=workshop.brief(order).replace("<|","< |"))
    for call in calls:
        if call["node"]=="draft":
            require(call["message"]==initial,"direct draft drift")
    result = dict(messages=len(calls),captured=data is not None)
    if data:
        graph = Lineage(**data["trial_graph"])
        graph.check()
        nodes = list(ordered(graph))
        result.update(actions(order,data["attempts"],nodes,calls))
    return result


def report(root):
    return baseline.report(root,styles=STYLES,modes=MODES,pairs=PAIRS,bind=binding)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]))))
