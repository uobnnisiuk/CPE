"""After-the-fact scope check on all installed candidates for the known paving order."""
from itertools import batched, combinations
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import composition, instruments, workshop
from cpe.studio.work import content
from cross_capacity211 import origin
from study_span207 import samples
from study_witness211 import compare


def run():
    order,draft,job,calls,_,pos = origin(210)
    task,plan,_ = composition.plan(order,draft,job["target"],calls[pos]["message"])
    frozen = decode(read(Path("records/e212/joint.json")))["plan"]
    require(task==job and plan==frozen and plan["action"]=="select" and
            len(plan["choices"])==3 and not plan["overflow"],"different opportunity")
    provider,target = job["provider"],job["target"]
    source = draft["units"][provider]
    products = {}
    for key,edit in sorted(plan["choices"].items()):
        body = composition.render(job,edit)
        text = content(workshop.combine(draft,target,body),order)
        require(text.startswith(source) and instruments.incident(order,text)["verdict"]=="Pass",
                "changed supplier or public failure")
        products[key] = text

    # Same first-two-values policy as E211. Each pair starts without any expected answers.
    alphabet = list(dict.fromkeys(v for ex in job["examples"] for v in ex["xs"]))[:2]
    pairs = {}
    for a,b in combinations(products,2):
        result = compare(job,[products[a],products[b]],alphabet)
        if result["witness"]:
            outcomes = result["witness"][target]
            result["witness"][target] = {a:outcomes["A"],b:outcomes["B"]}
        pairs[a+b] = result
    require(all(r["status"] in ("hold","disagreement") for r in pairs.values()),"missing evidence")

    # Separate, researcher-defined check from the known order. Come back to zero
    # between heights, so every absolute step is exercised in both directions.
    paths = [[0,*[x for height in group for x in (height,0)]]
             for group in batched(range(101),9)]
    paths.extend([[x] for x in (35,36,40,44,45)])
    require(all(len(xs)<=20 for xs in paths),"length")
    observed = {k:samples(order,text,paths) for k,text in products.items()}
    rows = []
    for i,xs in enumerate(paths):
        readings = {k:results[i][provider] for k,results in observed.items()}
        values = next(iter(readings.values()))
        require(all(encode(v)==encode(values) for v in readings.values()),"different upstream")
        steps = [abs(x-p) for p,x in zip([40]+xs[:-1],xs,strict=True)]
        reference = [max(0,x-4) for x in steps]
        require(encode(values)==encode(reference),"wrong excess")
        expected = [sum(x>4 for x in group) for group in batched(steps,5)]
        rows.append(dict(xs=xs,history=values,expected=expected,
                         outputs={k:r[i][target] for k,r in observed.items()}))
    return dict(order=version(order),plan=version(frozen),supplier=source,
                modules={k:version(text) for k,text in products.items()},pairs=pairs,scope=rows)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run()))
