"""Post-seal. Replay the first local decision and trace unmodified neighbors."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, conditions, construct, salvage
from cpe.studio.comparison import BRIEFING
from cpe.studio.lineage import Lineage
from cross_brief247 import request
from study_outcome import receipts
from study_production243 import report
from study_workshop import ordered

STYLES = ("baseunit","basealone","basereclaim","basebriefing")


def trace(order, book, calls, row, control, enabled):
    if not book:
        return None  # No sealed workshop graph.
    drafts = book["attempts"]
    graph = Lineage(**book["trial_graph"])
    graph.check()
    markers = [v for v in ordered(graph) if v["kind"]=="assignment"]
    require(len(markers)<=int(enabled),"unexpected repeated assignment")
    used = False
    local = []
    for i,slot in enumerate(row["slots"]):
        if calls[i]["state"]!="ok":
            continue
        name = slot["requested"]
        if name=="all":
            whole = branching.instructions(order)
            whole["text"] = branching.stable_request(order, "reclaim", whole["text"]).replace("<|","< |")
            require(calls[i]["message"]==whole, "different whole commission")
        if name in (None,"all"):
            continue
        current = drafts[row["slots"][i-1]["selected"]-1]
        call = calls[i]
        issued = i
        while issued and calls[issued-1]["state"]!="ok" and calls[issued-1]["message"]==call["message"]:
            issued -= 1
        require(i and call["node"]=="retry" and current["calls"]<=i and
                construct.frontier(order,current)[0]==name,"wrong local choice")
        api, = [a for a in order["api"] if a["name"]==name]
        failures = [r["id"] for r in current["trace"]["conditions"]
                    if r["name"]==name and r["result"] not in ("passed","unobserved")]
        plain = request(order,name)
        plain["text"] = branching.stable_request(order, "reclaim", plain["text"])
        view = conditions.assignment(plain,order,name,BRIEFING)
        reason = ("ordinary retry" if local else "no observation" if not salvage.observed(current)
                  else "no mismatch" if not failures else "unchanged" if view==plain
                  else "reserve" if len(view["text"].encode())>6100 else "eligible")
        apply = enabled and reason=="eligible"
        require(call["message"]==(view if apply else plain),"different assignment")
        if apply:
            marker, = markers
            require(marker["value"]==dict(active=current["number"],slot=issued+1,target=name,
                    order=version(order),purpose=version(api["purpose"]),failures=failures,
                    position=BRIEFING,plain=version(plain),message=version(view))
                    and current["decision"] in marker["parents"] and current["sources"][name] in marker["parents"],
                    "unbound purpose")
            scope, = [n["value"] for n in graph.nodes.values()
                      if n["kind"]=="scope" and version(marker) in n["parents"]]
            require(scope["base"]==current["candidate"] and scope["message"]==version(view)
                    and scope["unit"]==name and scope["response"]==slot["reply"],"different work")
            used = True
        proposal = slot["proposals"][0] if slot["proposals"] else None
        trial = row["trials"][proposal-1] if proposal else None
        unchanged = None
        if proposal and salvage.observed(drafts[proposal-1]):
            new = drafts[proposal-1]
            unchanged = (new["units"].keys()==current["units"].keys() and
                         all(new["units"][n]==src for n,src in current["units"].items() if n!=name))
        matched = bool(0<i<len(control) and control[i]["state"]=="ok"
                       and control[i]["seed"]==slot["seed"] and
                       control[i]["message"]==version(plain) and
                       control[i-1]["product"]==version(current["text"]))
        local.append(dict(slot=i+1,target=name,purpose=version(api["purpose"]),
                     base=version(current["text"]),evidence=failures,reason=reason,applied=apply,
                     message=slot["message"],proposal=proposal,others_preserved=unchanged,
                     proposed=trial and trial["independent"],adopted=trial and trial["adopted"],
                     held=slot["independent"],matched=matched,
                     same_reply=control[i]["reply"]==slot["reply"] if matched else None,
                     control_held=control[i]["independent"] if matched else None))
    require(used==bool(markers),"unaccounted assignment")
    return local


def audit(root):
    require(decode(read(root.parent/"e248"/"trials.json"))["selected"]==BRIEFING,"selection drift")
    data = decode(read(root/"production.json"))
    result = {}
    for key,job in data["orders"].items():
        for b in "ab":
            arms = job["arms"]
            control = arms["basereclaim"+b]["slots"]
            rows = {}
            starts = []
            for style in STYLES:
                order,book,calls = receipts(root,style+b,key)
                first = next((c for c in calls if c["node"]=="draft" and c["state"]=="ok"),None)
                if first:
                    starts.append((first["message"],first["response"]["text"],first["seed"]))
                rows[style] = trace(order,book,calls,arms[style+b],control,style=="basebriefing")
            result[key+"-"+b] = dict(arms=rows,same_initial=len(starts)==len(STYLES)
                                      and all(x==starts[0] for x in starts))
    return dict(position=BRIEFING,orders=result)


if __name__=="__main__":
    action,folder,*args = sys.argv[1:]
    root = Path(folder)
    require(action in ("audit","report"),"unknown study")
    result = audit(root) if action=="audit" else report(root,*map(Path,args),styles=STYLES)
    sys.stdout.buffer.write(encode(result))
