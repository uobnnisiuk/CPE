"""Separate actual prompt transport, text matches and observed reconstructions."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import branching,construct,runtime
from study_outcome import receipts


def significant(text):
    # A display comparison only. No equivalence or attribution claim.
    return [s for s in text.split("\n") if s.strip() and not s.lstrip().startswith("#")]


def report():
    rows = {}
    for mode,series in decode(read(Path("records/e227/known.json"))).items():
        order,book,calls = receipts(Path("records/e226"),mode,"q1")
        earlier = decode(read(Path("records/e226/comparison.json")))[mode]
        for key,v in series["branches"].items():
            if v["shown"]!="both":
                continue
            choice = v["choice"]
            name = choice["target"]
            live = book["attempts"][v["active"]-1]
            other = book["attempts"][choice["source"]-1]
            bare = branching.instructions(order,plan=dict(route="local",target=name))
            kind,packet = construct.excerpts(live,other,choice,bare)
            trial = v["call"]
            call, = [e["details"] for e in trial["events"] if e["event"]=="Inference"]
            msg = call["message"]
            require(kind=="both" and v["message"]==version(msg) and
                    version(packet)==v["packet"] and packet in msg["text"] and
                    call["response"]["prompt"]==version(runtime.adapter(mode).prompt(msg)),
                    "missing displayed evidence")
            units = branching.files(trial["product"],trial["public"].get("layout",{}))
            body = units.get(name)
            installed = set(v["held"])
            rejected = set(v["prior"])
            new = set(v["passed"])
            baseline = series["branches"][key.removesuffix("evidence")+"redirect"]
            require(all(v[k]==baseline[k] for k in ("active","seed","slot","choice")),"wrong pair")
            old = baseline["call"]["product"]
            same_slot = earlier["slot"]==v["slot"] and earlier["call"]["seed"]==v["seed"]
            rows[mode] = dict(slot=v["slot"],display_bytes=len(packet.encode()),
                              input_delta=trial["input"]-baseline["call"].get(
                                  "input",calls[v["slot"]-1]["count"]),
                              different=old!=trial["product"],
                              same_display_as_prior_comparison=significant(
                                  earlier["call"]["product"])==significant(trial["product"])
                                  if same_slot else None,
                              same_as_held=significant(body)==significant(live["units"][name]) if body else None,
                              same_as_reject=significant(body)==significant(other["units"][name]) if body else None,
                              held_only=sorted(installed-rejected),other_only=sorted(rejected-installed),
                              recovered=sorted((new-installed)&rejected),lost=sorted(installed-new),
                              joint=(installed|rejected)<=new)
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
