"""Public, recorded responses only. A changed commission cannot borrow an answer."""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio import components, reframe, runtime
from study_outcome import receipts
from study_preservation229 import replay
from study_signals276 import opening, panel


def study():
    setup, branches, unchanged = {}, {}, {}
    totals = Counter()
    for tag,root,key,mode,seed in panel():
        target = "basejointduty"+mode[-1]
        early = opening(root,key,mode,seed,setup)
        order, book, calls = receipts(root,mode,key)
        nodes = book["trial_graph"]["nodes"]
        duties = [nodes[d["result"]]["value"] for d in early["duties"]]
        left, lim = early["remaining"], setup["limits"]
        require(runtime.OPERATING[target][2]==seed and runtime.adapter(target).profile==
                setup["installation"] and runtime.allocation(target)==lim and left["calls"]>=3
                and left["tools_excluding_QA"]>=4 and left["tokens"]>=3*lim["context"]
                and left["output"]>=4800,"different opportunity")
        facts = components.reconsideration(order,duties,early["spent"]["output_tokens"])
        if facts:
            require(reframe.reconsider(order,{"observed":[]},"concise"),"pair unavailable")
            branches[tag] = facts
            continue
        raw = read(Path("examples",root.name,key+".json"))
        require(order==decode(raw),"different order")
        candidate, record = replay(raw,target,calls)
        require(not record["omitted"] and len(calls)==len(record["matched"]) and
                len(calls)==record["costs"]["calls"],"different commissions")
        require(candidate==book and not any(n["kind"]=="duty-replan" for n in
                candidate["trial_graph"]["nodes"].values()),"changed evidence, retention or product")
        totals.update(record["costs"])
        unchanged[tag] = dict(target=target,costs=record["costs"],
                              commissions=version(record["matched"]),material=version(book),
                              selections=[a["selected"] for a in book["attempts"]],
                              current=digest(book["current"].encode()))
    require(len(branches)==5 and len(unchanged)==30,"panel drift")
    return dict(branches=branches,unchanged=unchanged,replayed=dict(totals))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
