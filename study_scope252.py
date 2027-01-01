"""Post-seal diagnostic only. Move a post past each of two different recipients."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from study_movement153 import outcomes


def diagnostics():
    root = Path("records/e252")
    order = decode(read(Path("examples/e251/q1.json")))
    # Stage first. Open O is next to an aisle. R requires contact regardless
    # of aisle access. A post cannot obstruct a seat in front of the post.
    cases = [
        ("none",    ["O.", "R."],       [1,0],   ["..",".."]),
        ("behind",  ["O.", "R.", "P."], [1,0,0], ["..","..",".."]),
        ("between", ["O.", "P.", "R."], [1,0,0], ["..","..","X."]),
        ("before",  ["P.", "O.", "R."], [0,0,0], ["..","..","X."]),
        ("offset",  [".P", "O.", "R."], [0,1,0], ["..","..",".."]),
    ]
    names = [a["name"] for a in order["api"]]
    require(names==["aisle_counts","contact_map"],"unexpected roles")
    checks = {name:[dict(args=[row[1]],expected=row[i+2]) for row in cases]
              for i,name in enumerate(names)}
    result = {}
    for key,record in decode(read(root/"shared.json")).items():
        require(record["g1"]==version(order),"order drift")
        product = record["trial"]["product"]
        good = outcomes(order,product,checks)
        require(good is not None,"unobserved")
        result[key] = {label:[name for j,name in enumerate(names)
                              if 1+i+j*len(cases) not in good]
                       for i,(label,*_) in enumerate(cases)}
    return dict(cases=cases,failing_roles=result)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(diagnostics()))
