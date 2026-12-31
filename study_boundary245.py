"""Researcher-assisted limit only. Keep consumers fixed, vary the input boundary."""
import ast
from pathlib import Path
import sys

from cpe.studio import blocks, instruments
from cpe.plant import decode,encode,read,require,version
from cross_input245 import ROOT,connect,receipts,assess


def observe():
    rows = {}
    for suffix in "ab":
        order,book,_ = receipts(ROOT,"baseunit"+suffix,"q1")
        draft = book["attempts"][0]
        widths = {api["name"]:blocks.width(api["tests"]) for api in order["api"]}
        candidates = set(widths.values())-{None}
        require(len(candidates)==1,"ambiguous public counts")
        size, = candidates
        offsets = {}
        for fn in ast.parse(draft["text"]).body:
            indices = {n.slice.value for n in ast.walk(fn) if isinstance(n,ast.Subscript)
                       and isinstance(n.slice,ast.Constant) and type(n.slice.value) is int
                       and isinstance(n.value,ast.Subscript)
                       and isinstance(n.value.value,ast.Name) and n.value.value.id=="xs"}
            require(indices==set(range(size)),"offsets not aligned")
            offsets[fn.name] = sorted(indices)
        for kind,change in (("ordered",""),("reversed","[::-1]")):
            body = f"    return [xs[i:i+{size}]{change} for i in range(0, len(xs), {size})]\n"
            text = connect(order,draft,body)
            rows[kind+"-"+suffix] = dict(base=version(draft["text"]),widths=widths,offsets=offsets,
                record=dict(product=text,public=instruments.incident(order,text)))
    return rows


if __name__=="__main__":
    rows = observe()
    if len(sys.argv)>1:
        require(encode(rows)==read(ROOT/"boundary.json"),"unsealed intervention")
        rows = assess(rows,Path(sys.argv[1]))
    sys.stdout.buffer.write(encode(rows))
