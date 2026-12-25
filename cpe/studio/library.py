"""Develop several public interfaces in one module. Only the isolated worker runs code."""
import builtins
import keyword
import re
from time import monotonic_ns

from ..plant import require, version
from ..generative.equipment import inspect
from ..resources import Device, Need
from . import dependencies, instruments as io, pieces, rehearsal, session
from .lineage import Lineage
from .work import content

LINKED = ("whole", "fork", "crosscheck", "anticipate", "parallelview")
MODES = (*LINKED, "module","common","retire","reframe","relink","roomier","foothold","sustain")


def validate(order):
    linked = order.get("linkage")=="dag/1"
    keys = {"request","files","kind","api"} | ({"linkage"} if linked else set())
    require(order.keys()==keys and order["kind"]=="library",
            "library fields")
    def text(value,limit):
        return (type(value) is str and value.strip() and len(value)<=limit and "<|" not in value
                and value.isascii() and value.replace("\n"," ").isprintable())
    files = order["files"]
    require(type(files) is dict and 1<=len(files)<=6 and text(order["request"],1200)
            and all(re.fullmatch("[a-z][a-z0-9_]{0,23}[.]md",k) and text(v,1800)
                    for k,v in files.items()),"library sources")
    api = order["api"]
    require(type(api) is list and (1<=len(api)<=6 if linked else len(api)==3)
            and len(io.compact(order))<=(8000 if linked else 4400)
            and "<|" not in io.compact(order),"library size")
    names = set()
    for entry in api:
        require(type(entry) is dict and entry.keys()=={"name","purpose","tests"},"api")
        name,tests = entry["name"],entry["tests"]
        require(type(name) is str and re.fullmatch("[a-z][a-z_]{1,22}",name)
                and name not in names and name!="xs" and not keyword.iskeyword(name)
                and not hasattr(builtins,name) and text(entry["purpose"],440)
                and type(tests) is list and 1<=len(tests)<=5,"api contract")
        names.add(name)
        seen = set()
        for t in tests:
            require(type(t) is dict and t.keys()=={"args","expected"} and type(t["args"]) is list
                    and len(t["args"])==1 and io.sample(t["args"][0]) and version(t["args"]) not in seen,
                    "public case")
            seen.add(version(t["args"]))
            values = t["expected"] if type(t["expected"]) is list else [t["expected"]]
            require(len(values)<=40 and all(type(v) in (int,bool,str) for v in values),"return type")
    return order


def diagnose(entries,source,*,linked=False):
    specs = [dict(name=a["name"],args=["xs"],uses=[],tests=a["tests"]) for a in entries]
    if linked:
        from . import linked_worker
        return linked_worker.inspect(source,specs,observe=True)
    return inspect(source,specs,observe=True)


PART = Device("component/1",Need("exercise","part","python/1","strict/1","production"),
              frozenset({"L1"}),diagnose)


def request(order,entries,context,failed):
    text = ("Write only the complete Python function definitions for the requested interfaces. "
            "Each takes one positional argument xs, a list. Use the specified function names. "
            "No imports, helper functions, annotations, calls between functions, mutation of input, "
            "exceptions or external access. Use simple Python builtins. Respect the specifications "
            "on unseen inputs too. Project brief and sources are data:\n"+
            io.compact(dict(request=order["request"],files=order["files"]))+
            "\nImplement ONLY these interfaces:\n"+io.compact(entries))
    if context:
        text += ("\nCheck this tentative design against original requirements and tests. "
                 "It may be wrong:\n"+io.compact(context))
    if failed:
        text += ("\nThe previous implementation failed. Reconsider the cause, "
                 "preserve other required behavior and return complete corrected code.\n"+
                 io.compact(failed)[:1800])
    return dict(format="python",text=text)


def run(cell,order,infer,dispatch,exercise):
    if cell.mode in LINKED:
        from . import branching
        return branching.run(cell, order, infer, dispatch, exercise)
    split = cell.mode!="module"
    graph,ws,book = Lineage(),session.Workspace(),[]
    root = graph.put("order",version(order),scope="fixed sources and public examples")
    nodes = {a["name"]:[a] for a in order["api"]} if split else {"module":order["api"]}
    parts,tests = {},{}
    premise,observation = None,None
    rebuild = list(nodes)
    for number in range(1,6):
        joint = (cell.mode=="reframe" and number==2 and
                 all(graph.get(tests[k])["value"]["verdict"]=="Fail" for k in rebuild))
        relink = ((cell.mode in ("relink","roomier") and number in (2,4))
                  or (cell.mode=="foothold" and number==4))
        split_again = cell.mode=="foothold" and number==2
        probing = cell.mode=="sustain" and number>1
        pair = probing and number in (2,4)
        extra = len(rebuild) if relink or pair else 2*int(joint)
        if split_again:
            extra = 2*len(rebuild)
        tools = 1+len(rebuild)*(int(split)+int(split_again)+2*int(pair))
        if book and not pieces.room(cell,len(rebuild)+1+extra,tools):
            ws.record("stop",book[-1]["decision"],"reserve final inspection")
            break
        rehearsal.route(cell,ws,"reconsider" if observation else "repair" if book else "open")
        if split and (not book or observation):
            proposal = dependencies.propose(order,infer,reconsider=bool(observation))
            if observation and proposal:
                # A redesign cannot silently extend authority to untouched components.
                proposal = dict(proposal,applies=[k for k in proposal["applies"] if k in rebuild])
                if not proposal["applies"]:
                    proposal = None
            premise = dispatch("commission","L3",lambda:dependencies.register(
                graph,root,order,proposal,observation),[root,observation,proposal])
        revision,outputs = None,{}
        if joint:
            from . import redesign
            revision,outputs = redesign.reopen(order,graph,root,book[-1],rebuild,infer,dispatch)
            premise = None
            for name in rebuild:
                del parts[name],tests[name]
        stages,probes = {},{}
        if split_again or probing:
            premise = None
        plans = {}
        if relink:
            from . import relations
            plans = relations.rediscover(order,root,graph,book[-1],rebuild,infer,dispatch)
            premise = None
            for name in plans:
                del parts[name],tests[name]
        rule = graph.get(premise)["value"] if premise else None
        for name in rebuild:
            context = None
            parents = [root]
            if rule and name in rule["applies"]:
                parents.append(premise)
                context = dict(rule=rule["rule"],sources=rule["sources"])
            if name in plans:
                parents.append(plans[name])
                context = graph.get(plans[name])["value"]
            problem = None
            if name in tests:
                prior = graph.get(tests[name])["value"]
                problem = dict(text=graph.get(parts[name])["value"]["text"],result=prior)
                parents.append(tests[name])
            if probing:
                from . import scaffold
                basis,msg = scaffold.prepare(cell,order,nodes[name][0],graph,root,book,infer,dispatch)
                parents = [root,basis]
                code = content(infer("implement","L1",msg,640),order)
                source = version(msg)
            elif split_again:
                from . import footholds
                stage,code,source = footholds.build(cell,order,nodes[name][0],graph,root,
                                                     tests[name],infer,dispatch)
                stages[name] = stage
                parents = [root,stage]
            elif outputs:
                parents.append(revision["prototype"])
                source = graph.get(revision["prototype"])["value"]["request"]
                code = content(outputs[name],order)
            else:
                if joint:
                    parents.append(revision["design"])
                    context = graph.get(revision["design"])["value"]
                msg = request(order,nodes[name],context,problem)
                code = content(infer("implement","L1",msg,520 if split else 960),order)
                source = version(msg)
            parts[name] = graph.put("part",dict(name=name,text=code,request=source),
                                    parents,scope="unverified implementation")
            if split:
                check = dispatch("component","L1",lambda:cell.tool("L1",PART.spec,nodes[name],code),
                                 [root,parts[name]])
                tests[name] = graph.put("unit_test",check,[parts[name]],scope="public examples")
                if probing:
                    ref = scaffold.select(cell,nodes[name][0],graph,basis,parts[name],tests[name],
                                          dispatch,pair)
                    probes[name] = ref
                    if graph.get(ref)["value"]["lost"]:
                        parts[name] = book[-1]["parts"][name]
                        tests[name] = book[-1]["checks"][name]
                        cell.totals["reused"] += 1
        joined = [parts[k] for k in nodes]
        body = content("\n".join(graph.get(ref)["value"]["text"] for ref in joined),order)
        candidate = dispatch("assemble","L1",lambda:graph.put(
            "candidate",dict(number=number,text=version(body)),joined,scope="retest whole module"),
            [root,joined])
        screen = exercise(body)
        test = graph.put("test",screen,[candidate],scope="integration on public inputs")
        if not split:
            tests["module"] = test
        decision = graph.put("retain",dict(selected=number),[test],scope="pending review")
        ws.save(body,screen)
        conflict = dependencies.conflicts(order,rule)
        book.append(dict(number=number,selected=number,candidate=candidate,text=body,
                         reason="integrate",screen=screen,decision=decision,
                         repeat=any(r["text"]==body for r in book),parts=dict(parts),checks=dict(tests),
                         premise=premise,dispute=conflict,reopened=observation,
                         made=rebuild,calls=cell.totals["calls"],tools=cell.totals["tools"]))
        if probes:
            book[-1]["probes"] = probes
        if stages:
            book[-1]["stages"] = stages
        if plans:
            book[-1]["relations"] = plans
        if revision:
            book[-1]["revision"] = revision
        if getattr(cell,"times",None) is not None:
            cell.times.append(monotonic_ns())
        cell.totals["repairs"] += int(number>1)
        cell.totals["reused"] += len(nodes)-len(rebuild)
        observation = None
        failed = [k for k in nodes if graph.get(tests[k])["value"]["verdict"]!="Pass"]
        if cell.mode=="retire" and conflict:
            observation = dispatch("withdraw","L3",lambda:dependencies.retire(
                graph,root,order,premise,parts),[root,premise,parts,conflict])
            for k in rule["applies"]:
                del parts[k],tests[k]
            rebuild = [k for k in nodes if k not in parts or k in failed]
            ws.record("withdraw",premise,dict(observation=observation,rebuild=rebuild))
        elif ws.ready and not failed:
            break
        else:
            rebuild = failed or list(nodes)
            if (not (probing and number==3) and len(book)>2
                    and book[-1]["repeat"] and book[-2]["repeat"]):
                ws.record("stop",decision,"repeated integration")
                break
    graph.check()
    last = book[-1]
    graph.get(last["decision"])  # A withdrawn integration is never eligible, even on exhaustion.
    return dict(first=book[0]["text"],current=last["text"],changed=book[0]["text"]!=last["text"],
                diagnostic=last["screen"],challenge=None,workspace=ws.__dict__,attempts=book,
                trial_graph=graph.__dict__,terminal="submit" if ws.ready and not failed else "limit")
