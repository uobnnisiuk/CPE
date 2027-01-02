"""E276. Inspect early public evidence first, describe later public traces separately."""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import branching, salvage
from cpe.studio.comparison import BRIEFING
from cpe.studio.components import commission
from study_flow270 import flow
from study_outcome import receipts
from study_paths274 import charge


def panel():
    # E274's common orders plus the three E275 starts. No grade or shipment file.
    for n in range(259,276,2):
        root = Path("records","e"+str(n))
        for key in (("q1","q2","q3") if n==275 else ("q1","q2")):
            starts = (("a",71),) if n==275 else (("a",71),("b",83))
            for suffix,seed in starts:
                yield f"e{n}-{key}-{seed}", root, key, "baseretune"+suffix, seed


def detail(label):
    # These are labels in measured failures, not computed expectations.
    if " raised=" in label:
        return "raised"
    if label.endswith(" actual=None"):
        return "returned None"
    if label.endswith(" actual=tuple"):
        return "tuple (contents unseen)"
    require(" actual=" in label,"unexpected observation")
    return "other value"


def opening(root,key,mode,seed,setup):
    with ZipFile(root/(mode+".zip")) as z:
        path = key+"/runs/job/"
        raw = z.read(key+"/input.json")
        config = decode(z.read(path+"objective.json"))
        nodes = decode(z.read(path+"g3.json"))["material"]["trial_graph"]["nodes"]
        events = []
        for line in z.read(path+"events.jsonl").splitlines():
            event = decode(line)
            if event["event"] in ("Inference","Tool"):
                events.append(event)
                if len(events)==4:
                    break
    require([e["event"] for e in events]==["Inference","Tool"]*2,"unexpected opening")
    require(raw==read(Path("examples",root.name,key+".json")) and
            config["seed"]==seed and config["mode"]==mode,"order or start")
    profile = {k:config[k] for k in ("installation","limits")}
    if not setup:
        setup.update(profile)
    require(profile==setup,"different equipment or budget")
    order = decode(raw)
    first,second = order["api"]
    require(len(first["tests"])==4 and [t["args"] for t in first["tests"]]==
            [t["args"] for t in second["tests"]],"different public cases")
    jobs,obs = [e["details"] for e in events[::2]], [e["details"] for e in events[1::2]]
    facts = []
    for i,(api,c,t) in enumerate(zip(order["api"],jobs,obs),1):
        k = api["name"]
        ref, = [h for h,node in nodes.items() if node["kind"]=="duty-result"
                and node["value"]["slot"]==i]
        node = nodes[ref]
        value = node["value"]
        src = nodes[value["source"]]
        msg = commission(order,k,"")
        text = msg["start"]+c["response"]["text"]
        require(c["node"]=="piece" and c["seed"]==seed+i-1 and c["maximum"]==900
                and c["device"]==setup["installation"]["id"]
                and c["state"]=="ok" and c["message"]==msg and value["target"]==k
                and version(node)==ref and value["source"] in node["parents"]
                and version(src)==value["source"] and src["value"]==dict(target=k,slot=i,source=text)
                and value["screen"]==t["result"],"detached source or screen")
        screen = value["screen"]
        tr = branching.trace(dict(order,api=[api]),screen)
        observed = set(tr["calls"])=={k} and all(x["result"]!="unobserved" for x in tr["conditions"])
        passed = tr["passed"] if observed else None
        require(passed==value["passed"] and observed==value["retained"] and
                screen["checked"]==(4 if observed else 0),"partial or different evidence")
        facts.append(dict(slot=i,target=k,seed=c["seed"],request=version(msg),source=value["source"],
                          result=ref,passed=passed,held=observed,output=c["response"]["output"],
                          screen=screen,failures={str(j):detail(d) for j,d in screen.get("failures",[])}))
    spent = charge(jobs)
    spent.update(tools=len(obs),test_ns=sum(t["elapsed_ns"] for t in obs))
    lim = config["limits"]
    left = dict(calls=lim["calls"]-len(jobs),tools_excluding_QA=lim["tools"]-len(obs)-1,
                tokens=lim["tokens"]-spent["input_tokens"]-spent["output_tokens"],
                output=lim["output"]-spent["output_tokens"])
    n = sum(r["held"] for r in facts)
    group = "positive" if any(r["passed"] for r in facts) else (
        "neither observed","one observed zero","both observed zero")[n]
    return dict(group=group,g1=digest(raw),mode=mode,duties=facts,spent=spent,remaining=left)


def later(root,key,mode,initial):
    order,book,calls = receipts(root,mode,key)
    course = flow(order,book,calls)
    require([r["ref"] for r in course["roles"][:2]]==[d["result"] for d in initial["duties"]],
            "different opening")
    repeats = []
    for r in course["roles"][2:]:
        c = calls[r["slot"]-1]
        require(r["repeat"] and c["message"]==commission(order,r["name"],BRIEFING),"retry")
        repeats.append(dict(target=r["name"],passed=r["passed"],taken=r["taken"],
                            output=c["response"]["output"],slot=r["slot"]))
    drafts = book["attempts"]
    whole = [dict(slot=t["calls"],plan=t["plan"],held=t["selected"],
                  passed=t["trace"]["passed"] if salvage.observed(t) else None,
                  issue=t["screen"]["errors"][:1] if not salvage.observed(t) else [])
             for t in drafts]
    spent = charge(calls[2:])
    with ZipFile(root/(mode+".zip")) as z:
        tools = [e["details"] for e in map(decode,z.read(key+"/runs/job/events.jsonl").splitlines())
                 if e["event"]=="Tool"][2:]
    spent.update(tools=len(tools),test_ns=sum(t["elapsed_ns"] for t in tools))
    return dict(repeats=repeats,assembly=course["assembly"],attempts=whole,
                last_held=whole[whole[-1]["held"]-1]["passed"],spent=spent)


def study():
    setup = {}
    early = {tag:opening(root,key,mode,seed,setup) for tag,root,key,mode,seed in panel()}
    chosen = {k:r for k,r in early.items() if r["group"]!="positive"}
    failures = Counter(f for r in chosen.values() for d in r["duties"] for f in d["failures"].values())
    after = {tag:later(root,key,mode,chosen[tag]) for tag,root,key,mode,_ in panel() if tag in chosen}
    return dict(setup=setup,counts=Counter(r["group"] for r in early.values()),
                failures=failures,panel={k:[None if not d["held"] else len(d["passed"])
                                           for d in r["duties"]] for k,r in early.items()},
                initial=chosen,later=after)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
