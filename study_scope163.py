"""Audit which revision was possible, requested, integrated and retained after each observation."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio.instruments import compact
from cpe.studio.lineage import Lineage
from study_outcome import receipts
from study_pair162 import timeline, compare, safe
from study_workshop import ordered


def changes(data,calls,mode):
    if not data:
        return []
    trace = timeline(data,calls,True)
    graph = Lineage(**data["trial_graph"])
    drafts = {r["candidate"]:r for r in data["attempts"]}
    retries = iter(row for row in trace if row["stage"]=="retry")
    packet = restart = None
    for node in ordered(graph):
        kind,v = node["kind"],node["value"]
        if kind=="intervention-result":
            packet = v["report"]
            if packet["runs"]:
                reference = version(node)
        if kind=="restart-evidence":
            restart = v
            previous = version(node)
            if "earlier" in v:
                earlier = graph.get(reference)["value"]["report"]
                require(reference in node["parents"] and earlier["draft"]==v["earlier"]["draft"]
                        and [{k:value for k,value in r.items() if k!="changes"}
                             for r in earlier["runs"]]==v["earlier"]["runs"],"stale evidence")
        if kind=="scope":
            item = next(retries)
            message = calls[item["number"]-1]["message"]
            base = drafts[v["base"]]
            require(item["base"]==base["number"],"wrong base")
            if restart:
                require(mode=="rebasefacts" and previous in node["parents"] and
                        restart["selected"]==base["number"] and
                        all(r in base["trace"]["conditions"] and r["result"]!="unobserved"
                            for r in restart["public"]) and
                        message["text"].endswith(safe(compact(restart))),"unbound facts")
                item["restart"] = dict(source=restart.get("earlier",{}).get("draft"),
                    public=len(restart["public"]),runs=len(restart.get("earlier",{}).get("runs",[])))
            elif v["stalled"] and v["stalled"]%3==0:
                item["restart"] = dict(source=None,public=0,runs=0)
            if packet and packet["runs"]:
                require(reference in node["parents"] and packet["draft"]==item["base"],"stale trial")
                provisional = packet["runs"][0]["output"] if packet["hypothesis"]["scope"]=="local" else None
                if mode=="observedpair":
                    require(provisional==v["unit"] and "tentative" not in v,"changed baseline")
                else:
                    require(provisional==v["tentative"] and "start" not in message,"preselected target")
                admitted = v.get("admitted",True)
                item.update(tentative=provisional,admitted=admitted,
                            redirected=admitted and provisional!=v["unit"])
            else:
                require("tentative" not in v,"missing trial")
            restart = packet = None
        if kind=="effect":
            proposed,active = drafts[v["proposal"]],drafts[v["active"]]
            require(proposed["base"]==item["base"] and
                    proposed["plan"]["target"]==(item["unit"] or "all") and
                    proposed["selected"]==active["number"],"execution mismatch")
            item.update(candidate=proposed["number"],selected=active["number"],
                        impact=proposed["actual"],retained=sorted(name for name in active["sources"]
                          if base["sources"].get(name)==active["sources"][name]))
    require(next(retries,None) is None,"missing scope")
    return trace


def study(era):
    root = Path("records")/era
    modes = decode(read(root/"campaign.json"))["modes"]
    costs = decode(read(root/"comparison.json"))
    result = {}
    for k,row in costs["orders"].items():
        require(len(modes)==2 and row[modes[0]]["limits"]==row[modes[1]]["limits"],"arms")
        arms = {}
        for m in modes:
            _,data,calls = receipts(root,m,k)
            arms[m] = changes(data,calls,m)
        result[k] = dict(arms=arms,first_difference=compare(*arms.values()))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(sys.argv[1])))
