"""Counterfactual checks. Never fill missing model receipts from other slots."""
from pathlib import Path
import sys

from cpe.plant import encode
from study_routes240 import record


def known():
    return {f"{era}-{key}-{block}":record(Path("records")/era,key,block,"ifblocked",
              controls=(style,))
            for era,key,style in (("e224","q1","unit"),("e234","q1","reclaim"),
                                  ("e245","q2","reclaim"),("e249","q1","reclaim"),
                                  ("e249","q2","reclaim"))
            for block in "ab"}


def old_duties():
    """Only the duty phase following one stopped whole. No local continuation."""
    from types import SimpleNamespace
    from cpe.plant import decode,read,require,version
    from cpe.studio import components,instruments,runtime,work
    from study_routes240 import Missing
    from study_outcome import receipts

    root = Path("records/e249")
    first = decode(read(root/"duties.json"))
    later = decode(read(root/"retry.json"))
    rows = {}
    for key in ("q1","q2"):
        for b,seed in (("a",71),("b",83)):
            arm = "baseifblocked"+b
            raw,material,calls = receipts(root,"basereclaim"+b,key)
            initial = material["attempts"][0]
            require(not initial["units"] and not initial["trace"]["passed"] and
                    material["attempts"][1]["calls"]==2,"different entry")
            name = f"{key}-{seed}"
            base = first[name+"-plain"]
            require(base["g1"]==version(raw),"G1")
            trials = [c["record"] for c in base["parts"].values()]
            trials.extend(c["record"] for c in later[name+"-change"]["changes"].values())
            reserve = dict(tools=1,calls=1,input_tokens=calls[0]["count"],
                           output_tokens=calls[0]["response"]["output"])
            cell = SimpleNamespace(style="ifblocked",inference_limits=runtime.allocation(arm),
                                   totals=reserve)
            out = dict(jobs=[],assemblies=[])
            def put(kind,value,*parents):
                if kind=="duty-result":
                    out["jobs"].append(value)
                return version(value)
            def infer(node,role,msg,cap):
                i = reserve["calls"]
                matching = [c["details"] for t in trials for c in t["events"]
                            if c["event"]=="Inference" and c["details"]["message"]==msg
                            and c["details"]["seed"]==seed+i]
                if not matching:
                    raise Missing(version(msg))
                call, = matching
                response = call["response"]
                model = runtime.adapter(arm)
                require(call["state"]=="ok" and cap==call["maximum"]==900 and
                        call["device"]==model.profile["id"] and
                        response["prompt"]==version(model.prompt(msg)) and
                        response["seed"]==seed+i,"unmatched duty")
                reserve["calls"]+=1
                reserve["input_tokens"]+=response["input"]
                reserve["output_tokens"]+=response["output"]
                return response["text"]
            def screen(role,need,view,text):
                require(role=="L1" and need==work.CHECK,"unknown comparison")
                reserve["tools"]+=1
                return instruments.incident(view,text)
            def join(text,route,parent):
                product = work.content(text,raw)
                out["assemblies"].append(dict(product=version(product),
                                              public=screen("L1",work.CHECK,raw,product)))
            cell.tool = screen
            try:
                components.from_request(cell,raw,put,join,infer,lambda n,r,f,c:f(),reserve_whole=False)
            except Missing as gap:
                out["missing"] = gap.args[0]
            rows[name] = out
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(dict(preservation=known(),duties=old_duties())))
