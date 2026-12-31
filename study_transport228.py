"""After sealing: bind G3 sources to what actually reached the device and the next proposal."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, construct, runtime
from cpe.studio.lineage import Lineage
from study_outcome import receipts
from study_workshop import ordered


def trace(root,mode):
    order,book,calls = receipts(root,mode,"q1")
    if not book:
        return None
    graph = Lineage(**book["trial_graph"])
    graph.check()
    drafts = book["attempts"]
    output = []
    completed = 0
    pending = None
    retry = iter(c for c in calls if c["node"]=="retry" and c["state"]=="ok")
    tried = set()
    for node in ordered(graph):
        kind,v = node["kind"],node["value"]
        if kind=="retention":
            completed += 1
        elif kind=="subject":
            require(pending is None and completed,"duplicate subject")
            pending = node
        elif kind=="scope":
            call = next(retry)
            msg = call["message"]
            require(version(msg)==v["message"] and version(call["response"]["text"])==v["response"]
                    and call["response"]["prompt"]==version(runtime.adapter(mode).prompt(msg)),
                    "message or device prompt drift")
            history = drafts[:completed]
            held = history[history[-1]["selected"]-1]
            choice = construct.next_subject(held,history,tried)
            if pending is None:
                require(not choice,"unrecorded opportunity")
                continue
            value = pending["value"]
            name = v["unit"]
            require(choice and choice["target"]==name and value["active"]==held["number"]
                    and all(value[k]==x for k,x in choice.items()),"choice drift")
            other = history[choice["source"]-1]
            refs = {r[key] for r in (held,other) for key in ("decision",)}
            refs.update(r["sources"][name] for r in (held,other))
            require(refs.issubset(pending["parents"]) and version(pending) in node["parents"],
                    "detached sources")
            plain = branching.instructions(order,plan=dict(route="local",target=name))
            shown,packet = "none",""
            if choice["reason"]=="complement":
                tried.add((name,tuple(choice["held_only"]),tuple(choice["other_only"])))
                if mode.startswith("baseevidence"):
                    shown,packet = construct.excerpts(held,other,choice,plain)
            text = (plain["text"]+packet).replace("<|","< |")
            text += "\nOnly the function body remains to be completed. No other definitions."
            require(value["shown"]==shown and value["packet"]==version(packet) and
                    dict(plain,text=text,start="def "+name+"(xs):\n")==msg,"missing evidence")
            d = next((x for x in drafts if x["calls"]==call["number"]),None)
            out = dict(**value,slot=call["number"],seed=call["seed"],message=v["message"],
                       prompt=call["response"]["prompt"],packet_bytes=len(packet.encode()),
                       target_changed=name!=value["ordinary"],proposal=None)
            if d:
                require(d["base"]==held["number"] and d["plan"]["target"]==name
                        and version(node) in graph.get(d["candidate"])["parents"],"unbound proposal")
                seen = {i for a in history for i in a["trace"]["passed"]}
                current = set(d["trace"]["passed"])
                old = set(held["trace"]["passed"])
                alternate = set(other["trace"]["passed"])
                complete = all(r["result"]!="unobserved" for r in d["trace"]["conditions"])
                body = d["units"].get(name)
                out["proposal"] = dict(step=d["number"],installed=d["number"]==d["selected"],
                                      changed=body!=held["units"][name] if body else None,
                                      same_as_source=body==other["units"][name] if body else None,
                                      covered_pair=(old|alternate)<=current if complete else None,
                                      new_over_observed=sorted(current-seen) if complete else None)
            output.append(out)
            pending = None
    require(pending is None and next(retry,None) is None,"missing scope")
    return output


if __name__=="__main__":
    root = Path(sys.argv[1])
    modes = decode(read(root/"campaign.json"))["modes"]
    sys.stdout.buffer.write(encode({m:trace(root,m) for m in modes
                                   if m.startswith(("baseredirect","baseevidence"))}))
