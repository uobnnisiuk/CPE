"""Post-seal q1 reconstruction. Researcher-chosen edits, public G1 calibration only."""
from pathlib import Path
import sys

from cpe.plant import encode, require, version
from study_outcome import receipts
from study_recovery230 import evaluate


# Pin the exact parent sources used for line extraction. No cross-start imports.
PARENTS = {
    71: {3:"acce92b1e384e0b3705aba1c2b7aa7e8b1c94f55657548828262ff827fdf04bc",
         4:"6f8663800ec984c222126f5397ec534a63198379a81420bd12ee7f4683170271"},
    83: {1:"d5133fa46568e982c9462e0a5b5d8fcbffdc9e856c0036447033e77d4e7ea709",
         3:"9598cc260fe36a1e03cb6209ce6366539460ccaceb4f93036787e4000a9e239c",
         4:"b4555964a2b399c60b548d107f056265a15571919ceffd77b70a1559d06e190b"},
}


def reconstruct(seed, sources):
    """Reuse the third margin's step, not its pixel count. Keep each original loop."""
    base = 4 if seed==71 else 1
    lines = sources[base].splitlines(keepends=True)
    step = sources[3].splitlines(keepends=True)[11 if seed==71 else 23]
    end = 17 if seed==71 else 14
    preview = "".join(lines[:end])
    fixed = "".join([*lines[:6],step,*lines[9 if seed==71 else 7:end]])
    yield "step_only",fixed+"".join(lines[end:])

    # Researcher-written data flow: keep the original scan and pass the
    # corresponding sampled count to the fourth draft's margin arithmetic.
    fourth = sources[4].splitlines()
    name = "total_shown" if seed==71 else "count"
    guard = fourth[21:23] if seed==71 else fourth[26:28]
    calc,emit = fourth[33:35] if seed==71 else (fourth[38],fourth[42])
    def connect(upstream, *, guarded=False, raw=False):
        body = ["def left_margins(xs):","    result = []","    sizes = preview_widths(xs)",
                "    for i in range(len(xs)):","        width = xs[i]",
                "        "+name+" = sizes[i]"]
        if guarded:
            body.extend([*guard,"            continue"])
        # Only 71 lacks the margin's display-width operand. This substitution
        # is supplied from G1 by the researcher, not found as a working margin.
        expression = calc if raw or seed==83 else calc.replace("width -","96 -")
        return upstream+"\n"+"\n".join([*body,expression[4:],emit[4:],"    return result",""])

    yield "without_step",connect(preview)
    yield "guarded",connect(fixed,guarded=True)
    if seed==71:
        yield "raw_span",connect(fixed,raw=True)
    yield "combined",connect(fixed)


def study():
    records,variants,versions = {},{},{}
    for mode,seed in (("baseunita",71),("baseunitb",83)):
        order,book,calls = receipts(Path("records/e236"),mode,"q1")
        require(version(order)=="2c10b92e62d622ece9b3a8ef3d8108fb02c4d3795ebffe34e2a99cd70ffe18e0"
                and calls[0]["seed"]==seed,"different start")
        trials = book["attempts"]
        require(len(trials)==5 and all(d["number"]==i and d["screen"]["checked"]==8
                and d["trace"]["passed"]==[] for i,d in enumerate(trials,1)),"different baseline")
        sources = {i:trials[i-1]["text"] for i in PARENTS[seed]}
        require({i:version(t) for i,t in sources.items()}==PARENTS[seed],"source drift")
        records[str(seed)] = dict(mode=mode,parents={str(i):h for i,h in PARENTS[seed].items()},
                                  original_public=[d["trace"]["passed"] for d in trials])
        for operation,text in reconstruct(seed,sources):
            key = f"{seed}-{operation}"
            require(all(text!=d["text"] for d in trials),"not a new version")
            v = evaluate(order,text)
            trace = v["trace"]
            require(v["text"]==text and len(trace["conditions"])==8 and
                    all(c["result"]!="unobserved" for c in trace["conditions"]),
                    "incomplete calibration")
            versions[key] = text
            variants[key] = dict(product=version(text),public=trace["passed"],
                                 uses=trace["calls"]["left_margins"]["uses"])
    return dict(order=version(order),scope="assisted public only",sources=records,
                variants=variants),order,versions


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()[0]))
