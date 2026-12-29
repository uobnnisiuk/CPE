"""E199 supported diagnosis only. Never supply these models to production.

The researcher wrote both models from the public requests, API descriptions
and camera.md / panel.md in examples/{e193,e196}/q2.json. Public examples
measure the generated modules. No inference, independent grades or delivery.
"""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import branching, folding, instruments


# The camera's end is exclusive. Overlap extends it only when necessary.
CAMERA = dict(
    init="end = 0\nmarks = []\nclips = []",
    event="""if x == 3:
    end = i
elif x == 1:
    end = max(end, i + 3)
elif x == 2:
    end = max(end, i + 5)
if i < end:
    if not marks or marks[-1] == 0:
        clips.append(0)
    clips[-1] = clips[-1] + 1
    marks.append(1)
else:
    marks.append(0)""",
    out_recording="marks",
    out_clip_lengths="clips",
)

# Only an accepted press changes its own next eligible second.
PANEL = dict(
    init="ready = [0] * 4\naccepted = []\ncounts = [0] * 4",
    event="""if x > 0 and i >= ready[x - 1]:
    ready[x - 1] = i + 3
    accepted.append(x)
    counts[x - 1] = counts[x - 1] + 1
else:
    accepted.append(0)""",
    out_accepted_presses="accepted",
    out_button_counts="counts",
)


def inspect(order, model):
    source = folding.render(order,model)
    require(type(source) is str and source,"unusable model")
    report = instruments.incident(order,source)
    trace = branching.trace(order,report)
    require(report["verdict"] in ("Pass","Fail") and report.get("layout")
            and report["checked"]==len(trace["conditions"])
            and all(r["result"]=="passed" or " actual=" in r["result"]
                    for r in trace["conditions"]),
            "incomplete isolated public run")
    return dict(model=version(model),product=digest(source.encode()),
                verdict=report["verdict"],checked=report["checked"],passed=trace["passed"])


def compare(era,pin,model,before,after):
    path = Path("examples")/era/"q2.json"
    raw = read(path)
    require(digest(raw)==pin,"changed public order")
    order = instruments.validate(decode(raw))
    a,b = ("out_"+entry["name"] for entry in order["api"])
    require(model["event"].count(before)==1 and model[a]!=model[b],"ambiguous intervention")
    swapped = {**model,a:model[b],b:model[a]}
    changed = dict(model,event=model["event"].replace(before,after,1))
    return dict(order=str(path),sha256=pin,changed_update=[before,after],
                supplied=inspect(order,model),swapped_outputs=inspect(order,swapped),
                changed_state=inspect(order,changed))


def report():
    return dict(scope="researcher-supplied models on known public examples only",
                e193=compare("e193","f24c58f9d9702c7eef592ca479fa1fecc9dfce9bfb278bfa1aef5f51eef9718e",
                             CAMERA,"end = i\n","end = i + 1\n"),
                e196=compare("e196","e5db0290299283db82b16e71dda723fb0a81a7552182d6ea669cb090745bd6e1",
                             PANEL,"ready[x - 1] = i + 3","ready[x - 1] = i + 4"))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
