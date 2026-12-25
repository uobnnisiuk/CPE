"""Offline, following studio_evidence check. Link every retained part to the edited text."""
from graphlib import TopologicalSorter
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, require, version
from cpe.studio import instruments as io, prototypes
from cpe.studio.work import content
from cpe.studio.lineage import Lineage
from study_discovery import inspect
from study_e77 import curve
from study_freedom import summarize


def assembled(order, graph, root, prior, item, calls, tools):
    work = item["development"]
    slots = work["slots"]
    old = prior.get("development",{}).get("slots",{})
    kept = sorted(k for k in old if slots.get(k)==old[k])
    require(sorted(work["retained"])==kept, "incorrect carry count")
    steps = work["finding"]["steps"]
    join = graph.get(work["assembly"])
    require(join["kind"]=="assembly" and steps[-1]["slots"]==slots and
            join["value"]==dict(slots=slots,output=version(item["text"])) and
            join["parents"][0]==steps[-1]["question"] and
            set(join["parents"][1:])==set(slots.values()), "wrong assembly")
    # Publication order is the ordered edge list, never JSON key order.
    parts = [graph.get(k) for k in join["parents"][1:]]
    messages = [c["response"]["text"] for c in calls if c["node"]=="part"]
    actions = []
    passages = [c for c in calls if c["node"]=="use_passage"]
    sequence = [s["passage"] for s in steps if "passage" in s]
    restored = all(s.get("method")=="restore" for s in steps)
    require((len(passages)==len(sequence) or (restored and not passages))
            and len(sequence)==len(set(sequence)), "different source count")
    if sequence:
        from cpe.studio import links,weave
        index = weave.inputs(order,graph,steps[-1]["observation"])
        if restored:
            active = [s["passage"] for s in prior["development"]["finding"]["steps"]
                      if s["result"] in old]
            require(sequence==active and prior["screen"]["verdict"]=="Fail","changed sources")
        else:
            select, = [c for c in calls if c["node"]=="arrange"]
            require(sequence==weave.arrange(order,index,lambda *a:select["response"]["text"]),
                    "different design")
    choices = iter(passages)
    for step in steps:
        node = graph.get(step["question"])
        require(node["kind"]=="question" and node["parents"][:2]==[root,prior["decision"]],
                "work on wrong contract or iteration")
        goal = node["value"]
        actions.append(goal["action"])
        if "passage" in step:
            key = step["passage"]
            selection = (dict(use="retain") if restored else
                         links.read_reply(next(choices)["response"]["text"],["use","text"]))
            expected = weave.render(index[key],selection)
        if step["result"] in step["slots"]:
            made = graph.get(step["slots"][step["result"]])
            require(made["parents"][0]==step["question"] or (restored and step["result"] in kept),
                    "different question")
            fields = {}
            if step["observation"]:
                obs = graph.get(step["observation"])
                program = graph.get(obs["parents"][0])
                report = obs["value"]
                require(made["parents"][1:]==[step["observation"]] and
                        report["contract"]==version(order) and report["artifact"]==version(program["value"])
                        and report["status"]=="recorded", "unbound measurement")
                fields = report["payload"]
            if "passage" in step:
                require(made["value"]["references"]==[key] and made["value"]["text"]==expected,
                        "different inclusion")
            else:
                require(any(matches(raw,order,fields,made["value"]) for raw in messages), "part not generated")
    for part in parts:
        require(part["kind"]=="part" and version(part)==slots[part["value"]["slot"]],"mismatched unit")
    require(content("\n".join(p["value"]["text"] for p in parts),order)==item["text"],"regenerated join")
    return join["value"], dict(action="build", actions=actions, parts=len(parts), retained=kept,
            links=[x for p in parts for x in p["value"]["references"]],
            measurements=sum(t["device"]=="prototype/1" for t in tools))


def matches(text,order,fields,part):
    try:
        body,refs = prototypes.bind_values(text,fields) if order["kind"]=="argument" else (text,[])
        return (bool(body.strip()) and "<|" not in body and
                content(body,order).strip()==part["text"] and part["references"]==refs)
    except prototypes.BadLink:
        return False


def disposition(material):
    """Distinguish parts the editor actually joined from inputs only seen during planning."""
    if not material:
        return {}
    graph = Lineage(**material["trial_graph"])
    book = material["attempts"]
    depths = {}
    for ref in TopologicalSorter({k:v["parents"] for k,v in graph.nodes.items()}).static_order():
        require(ref in graph.nodes,"missing origin")
        depths[ref] = 1+max((depths[p] for p in graph.nodes[ref]["parents"]),default=0)
    chosen = book[book[-1]["selected"]-1]
    def parts(item):
        return set(item.get("development",{}).get("slots",{}).values())
    created = {ref for ref,node in graph.nodes.items() if node["kind"]=="part"}
    joined = [parts(i) for i in book]
    kept = parts(chosen)
    require(set.union(*joined)<=created, "unknown part")
    repeated = {r for r in created if sum(r in j for j in joined)>1}
    return dict(created=len(created),ever_joined=len(set.union(*joined)),reused=len(repeated),
                in_selected=len(kept),reused_in_selected=len(kept & repeated),
                measured_fields_in_selected=sum(len(graph.get(r)["value"]["references"]) for r in kept),
                selection_depth=depths[chosen["candidate"]])


def analyze(root):
    summary = summarize(root)
    grades = decode((root/"results.json").read_bytes())["arms"]
    seen, arms, first, budgets = {}, {}, {}, {}
    for mode in decode((root/"campaign.json").read_bytes())["modes"]:
        tasks = {}
        with ZipFile(root/(mode+".zip")) as z:
            for key, variants in summary["orders"].items():
                status = variants[mode]
                job = key+"/runs/job/"
                material = decode(z.read(job+"g3.json"))["material"]
                events = [decode(s) for s in z.read(job+"events.jsonl").splitlines()]
                calls = [e["details"] for e in events if e["event"]=="Inference"]
                initial = version({k:calls[0].get(k) for k in
                                   ("device","seed","message","maximum","response")}) if calls else None
                require(status["limits"]==budgets.setdefault(key,status["limits"]),"different allocation")
                code = decode(z.read(key+"/input.json"))["kind"]==io.CODE
                builder = (mode in ("weave","pieces","recover") and not code)
                row = inspect(z,key,status,grades[mode][key]["grades"],seen,mode=mode,
                              compose_parts=assembled if builder else None)
                history = material["workspace"]["history"] if material else []
                if mode in ("deduce","recount","align"):
                    segment = []
                    for c in calls:
                        if c["node"] in ("derive","select","polish"):
                            break
                        segment.append({f:c.get(f) for f in ("node","device","seed","message","maximum","response")})
                    row["pre_challenge"] = version(segment)
                    if mode in ("recount","align"):
                        row["experiment"] = version([{f:c.get(f) for f in ("device","seed","message","maximum","response")}
                            for c in calls if c["node"]=="derive"])

                stops = [step["observation"] for step in history if step["operation"]=="stop"]
                work = [h["observation"] for h in history if h["operation"]=="develop"]
                reason = ("no material" if not material else stops[-1] if stops else
                          "public contract" if code and material["diagnostic"]["verdict"]=="Pass"
                          else "draft ceiling")
                last = row["trials"][-1]["calls"] if row["trials"] else 0
                row.update(parts=disposition(material),stop=reason, work_steps=len(work), calls_after_choice=len(calls)-last,
                           opening=initial, matched=bool(initial) and initial==first.setdefault(key,initial))
                if mode in ("deduce","recount","align") and row["parts"]:
                    # References here include hypotheses. Don't count them as measured fields.
                    row["parts"]["context_links_in_selected"] = row["parts"].pop("measured_fields_in_selected")
                tasks[key] = row
        rows = list(tasks.values())
        arms[mode] = dict(tasks=tasks,
            by_round=[curve(rows,"round",k) for k in range(1,6)],
            by_calls=[curve(rows,"calls",k) for k in (1,6,12,18,24)],
            by_tokens=[curve(rows,"tokens",k) for k in (1000,5000,10000,20000,36000,70000)],
            by_time=[curve(rows,"decision_ns",k*10**9) for k in (30,60,120,240,480,1200,2100)])
    return arms


if __name__=="__main__":
    sys.stdout.buffer.write(encode(analyze(Path(sys.argv[1] if len(sys.argv)>1 else "records/e84"))))
