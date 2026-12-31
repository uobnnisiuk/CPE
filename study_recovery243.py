"""Isolate what a bounded E234 recovery could expose after the matched diagnostic."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import instruments,salvage
from cpe.studio.work import content
from cross_supply243 import opportunities


def examine(root):
    data = decode(read(root/"supply.json"))
    cases = {}
    for key,order,*_ in opportunities():
        for mode,item in data[key]["rows"].items():
            record = item["record"]
            if record["public"]["checked"]:
                continue
            source = record["product"]
            check = instruments.incident(order,source)
            require(check==record["public"],"different rejection")
            step = salvage.alternative(order,dict(text=source,screen=check),True)
            row = dict(original=version(source),reason=check["errors"])
            cases[key+"/"+mode] = row
            if step:
                edit,proposal = step
                text = content(proposal,order)
                public = instruments.incident(order,text)
                row.update(edit=edit,text=text,product=version(text),public=public)
    return cases


def assess(root,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    cases = decode(read(root/"recovery.json"))
    orders = {key:o for key,o,*_ in opportunities()}
    result = {}
    for name,row in cases.items():
        if "product" not in row or not row["public"]["checked"]:
            continue
        require(row["product"]==version(row["text"]),"changed intervention")
        key = name.split("/")[0]
        era,q,_ = key.split("-")
        bank = snapshot(private/era/"exam",decode(read(root.parent/era/"results.json"))["criteria"])
        accepted = outcomes(orders[key],row["text"],decode(bank[q+".exam.json"]))
        result[name] = dict(product=row["product"],passed=None if accepted is None else len(accepted))
    return result


if __name__=="__main__":
    args = list(map(Path,sys.argv[1:]))
    sys.stdout.buffer.write(encode(examine(*args) if len(args)==1 else assess(*args)))
