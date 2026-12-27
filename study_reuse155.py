"""After sealing only. A proposed rule and a call edge are not evidence of semantic use.

Compare both arms on the direction proposed in sharedrule. The intervention
measures sensitivity on the consumer's public cases only, including on rejected
drafts. A missing or incomplete observation cannot establish a loss.
"""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import branching, construct, instruments, workshop
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from study_outcome import receipts
from study_workshop import ordered


def passed(trace,name):
    cases = [r for r in trace["conditions"] if r["name"]==name]
    if not cases or any(r["result"]=="unobserved" for r in cases):
        return None
    return [r["case"] for r in cases if r["result"]=="passed"]


def sensitivity(order,draft,pair):
    provider,consumer = pair["provider"],pair["consumer"]
    trace = draft["trace"]
    layout = trace["calls"]
    before = passed(trace,consumer)
    result = dict(public_passed=before,direct=None,reachable=None,intervention=None)
    if not layout:
        return result
    result.update(direct=provider in layout[consumer]["uses"],
                  reachable=consumer in branching.consequences(layout,[provider]))
    if not result["reachable"] or before is None:
        return result
    # Use the isolated parser's spans. Preserve every other definition in place.
    span = layout[provider]
    lines = draft["text"].replace("\r\n","\n").replace("\r","\n").split("\n")
    lines[span["start"]-1:span["end"]] = ["def "+provider+"(xs):","    return None"]
    report = instruments.incident(order,"\n".join(lines))
    after = passed(branching.trace(order,report),consumer)
    result["intervention"] = dict(public_passed=after,
        lost=None if after is None else sorted(set(before)-set(after)))
    return result


def hypothesis(order,nodes,calls,initial):
    asked = [n for n in nodes if n["kind"]=="dependency"]
    replies = [c for c in calls if c["node"]=="dependency" and c["state"]=="ok"]
    require(len(asked)==len(replies)<=1,"unbound dependency")
    if not asked:
        return None
    call, = replies

    def recorded(node,role,message,limit):
        require(node==call["node"] and version(message)==version(call["message"]),
                "different dependency request")
        return call["response"]["text"]

    pair = construct.shared_pair(order,recorded)
    require(initial["candidate"] in asked[0]["parents"]
            and asked[0]["value"]==dict(request=version(order),proposal=pair),
            "different dependency hypothesis")
    return pair


def use(order,graph,node,base,pair,call,proposal):
    """Bind the intended link to the active provider and the actual retry."""
    item = node["value"]
    name,provider = item["target"],item["provider"]
    require(pair and construct.apply_pair(pair,base)==(name,provider)
            and item["base"]==base["candidate"] in node["parents"],"wrong derivation")
    head = "def "+name+"(xs):\n"
    if provider:
        ref = item["source"]
        source = graph.get(ref)
        require(ref==base["sources"][provider] and ref in node["parents"]
                and source["kind"]=="source" and source["value"]==dict(
                    name=provider,text=base["units"][provider]),"stale provider")
        head += "    shared_value = "+provider+"(xs)\n"
    require(call["message"]["start"]==head and pair["rule"] in call["message"]["text"],
            "changed retry prefix or rule")
    event = dict(base=base["number"],target=name,provider=provider,source=item["source"],
                 proposed=proposal and proposal["number"])
    if proposal:
        raw = call["response"]["text"]
        body = content(raw if raw.lstrip().startswith(head.rstrip()) else head+raw,order)
        units = branching.files(base["text"],base["trace"]["calls"])
        rebuilt = workshop.combine(dict(units=units),name,body)
        require(proposal["base"]==base["number"] and content(rebuilt,order)==proposal["text"],
                "different proposed integration")
        if provider:
            event["same_source"] = proposal["sources"].get(provider)==item["source"]
    return event


def arm(order,data,calls,grades,mode,pair):
    if not data or not data["attempts"]:
        return None,pair
    graph = Lineage(**data["trial_graph"])
    graph.check()
    nodes = list(ordered(graph))
    drafts = data["attempts"]
    if mode=="sharedrule":
        pair = hypothesis(order,nodes,calls,drafts[0])
    else:
        require(not any(n["kind"] in ("dependency","derive-use") for n in nodes),
                "unexpected control intervention")
    trials,uses = [],[]
    for d in drafts:
        candidate = graph.get(d["candidate"])
        grade = grades["trial"+str(d["number"])]
        require(candidate["kind"]=="candidate" and candidate["value"]==dict(
                    number=d["number"],text=version(d["text"]),plan=d["plan"])
                and grade["product"]==digest(d["text"].encode())
                and d["trace"]==branching.trace(order,d["screen"])
                and d["units"]==branching.files(d["text"],d["trace"]["calls"]),"draft drift")
        row = dict(draft=d["number"],base=d["base"],target=d["plan"]["target"],
                   selected=d["selected"])
        if pair:
            row.update(sensitivity(order,d,pair))
        trials.append(row)
    active = None
    for i,node in enumerate(nodes):
        if node["kind"]=="retention":
            active = drafts[node["value"]["selected"]-1]
        if node["kind"]!="derive-use":
            continue
        scope = nodes[i+1]
        value = scope["value"]
        require(scope["kind"]=="scope" and value["base"]==active["candidate"]
                and value["unit"]==node["value"]["target"],"wrong retry scope")
        product = nodes[i+2]
        require(product["kind"] in ("candidate","discard"),"missing retry outcome")
        proposal = drafts[product["value"]["number"]-1] if product["kind"]=="candidate" else None
        require(not proposal or proposal["candidate"]==version(product),"unbound proposal")
        matches = [c for c in calls if c["node"]=="retry" and c["state"]=="ok"
                   and version(c["message"])==value["message"]
                   and version(c["response"]["text"])==value["response"]
                   and (not proposal or c["number"]==proposal["calls"])]
        require(matches,"unbound retry")
        call = matches[0]
        uses.append(use(order,graph,node,active,pair,call,proposal))
    return dict(asked=any(n["kind"]=="dependency" for n in nodes),uses=uses,trials=trials),pair


def study(root):
    arms = decode(read(root/"results.json"))["arms"]
    require(arms["sharedrule"].keys()==arms["isolateunit"].keys(),"unmatched orders")
    result = {}
    for key in arms["sharedrule"]:
        require(Path(key).name==key,"invalid order key")
        original = decode(read(Path("examples")/root.name/(key+".json")))
        require(original["kind"]=="library" and original["linkage"]=="dag/1","linked orders only")
        rows,pair = {},None
        for mode in ("sharedrule","isolateunit"):
            order,data,calls = receipts(root,mode,key)
            require(version(order)==version(original),"order drift")
            rows[mode],pair = arm(order,data,calls,arms[mode][key]["grades"],mode,pair)
        result[key] = dict(hypothesis=pair,arms=rows)
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path("records/e155"))))
