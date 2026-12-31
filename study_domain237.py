"""Post-seal E236 scanner only. Independent G1 derivation, never a synthesis input."""
import ast
from pathlib import Path
import sys

from cpe.plant import encode, require, version
from cpe.studio import linked_worker, mapchain
from study_outcome import receipts


G1 = "2c10b92e62d622ece9b3a8ef3d8108fb02c4d3795ebffe34e2a99cd70ffe18e0"
PRODUCT = "5310b07c39a9414c99dfe8682a5a64406cbee1a6b217d3160bde240898d9f3e4"
DISPLAY, LEFT = "preview_widths", "left_margins"
WIDTHS = range(1,2049)


def recover():
    """Reconstruct each prefix separately, before deriving any extra observations."""
    sources = {}
    for mode in ("baseunita","baseunitb"):
        order,book,_ = receipts(Path("records/e236"),mode,"q1")
        require(version(order)==G1,"different order")
        first,two = book["attempts"][:2]
        require([first["selected"],two["selected"]]==[1,2],"different active prefix")
        _,choice = mapchain.plan(order,two,[first,two],mapchain.aligned(order))
        require(choice and version(choice[1])==PRODUCT,"different proposal")
        sources[mode] = choice[1]
    require(len(set(sources.values()))==1,"different versions")
    return order,sources["baseunita"]


def scan(width):
    # Try steps from one. Stop each simulation at overflow or end of source.
    for step in range(1,width+1):
        pixel = shown = 0
        while pixel<width and shown<=96:
            shown += 1
            pixel += step
        if shown<=96:
            break
    # Allocate spare pixels alternately, starting with the right.
    left = right = 0
    while left+shown+right<96:
        if right==left:
            right += 1
        else:
            left += 1
    return step,shown,left


def step_probe(text):
    """A different artifact exposing just the divisor. Not an output of the product."""
    first,last = ast.parse(text).body
    for fn,sequence in ((first,"xs"),(last,DISPLAY+"(xs)")):
        statement, = fn.body
        result = statement.value
        loop, = result.generators
        require(type(statement) is ast.Return and type(result) is ast.ListComp
                and not loop.ifs and not loop.is_async and ast.unparse(loop.target)=="value"
                and ast.unparse(loop.iter)==sequence,"different iteration")
        require(all(type(n) in (ast.BinOp,ast.FloorDiv,ast.Sub,ast.UnaryOp,ast.USub,ast.Load)
                    or type(n) is ast.Name and n.id=="value"
                    or type(n) is ast.Constant and type(n.value) is int
                    for n in ast.walk(result.elt)),"non-local expression")
    quotient = first.body[0].value.elt.operand
    require(type(quotient.op) is ast.FloorDiv,"different divisor")
    return "def strides(xs):\n    return ["+ast.unparse(quotient.right)+" for value in xs]\n"


def check(text, groups, fields, table):
    """Use the unmodified judge in bounded batches, counting complete list checks."""
    passed = {name:0 for name in fields}
    for start in range(0,len(groups),256):
        batch = groups[start:start+256]
        specs = [dict(name=name,args=["xs"],uses=[],
                      tests=[dict(args=[xs],expected=[table[w][col] for w in xs]) for xs in batch])
                 for name,col in fields.items()]
        report = linked_worker.inspect(text,specs,observe=True)
        n = len(batch)
        require(report["checked"]==n*len(fields) and
                (report["verdict"]=="Pass" or report.get("failures")),"incomplete inspection")
        failures = {i for i,_ in report.get("failures",[])}
        for i,name in enumerate(fields):
            passed[name] += sum(i*n+j not in failures for j in range(1,n+1))
    return dict(lists=len(groups),positions=sum(map(len,groups)),passed=passed)


def study():
    order,text = recover()
    table = {w:scan(w) for w in WIDTHS}
    fields = {DISPLAY:1,LEFT:2}
    public = [t["args"][0] for t in order["api"][0]["tests"]]
    for a in order["api"]:
        require(a["tests"]==[dict(args=[xs],expected=[table[w][fields[a["name"]]] for w in xs])
                             for xs in public],"inconsistent public example")
    def coverage(rows):
        widths = {w for xs in rows for w in xs}
        steps = {table[w][0] for w in widths}
        pairs = {(table[w][1],table[w][2]) for w in widths}
        margins = {m for _,m in pairs}
        return dict(widths=len(widths),steps=sorted(steps),displayed=len({d for d,_ in pairs}),
                    margins=len(margins),ambiguous_inverse=sum(
                        sum(y==m for _,y in pairs)>1 for m in margins))
    singles = [[w] for w in WIDTHS]
    # Each legal width occurs once at each of twenty positions, with wraparound.
    shifts = [[WIDTHS[(i+j)%len(WIDTHS)] for j in range(20)] for i in range(len(WIDTHS))]
    sequence = [1,2048,97,96,97,95,192,193,191,2,3,4,2048,1,94,95,96,97,98,99]
    probe = step_probe(text)
    return dict(order=G1,product=PRODUCT,starts=[71,83],prefix=2,
                public_coverage=coverage(public),domain_coverage=coverage(singles),
                public=check(text,public,fields,table),single=check(text,singles,fields,table),
                rotations=check(text,shifts,fields,table),
                prefixes=check(text,[sequence[:n] for n in range(21)],fields,table),
                separate_divisor_probe=dict(product=version(probe),
                    single=check(probe,singles,{"strides":0},table)))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
