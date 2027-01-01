"""Independent reading material for an ancillary diagnosis, not for dispatch."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version


def packets(trials):
    packets = {}
    index = {}
    for name,task in trials["jobs"].items():
        era,key = name.split("-")
        order = decode(read(Path("examples")/era/(key+".json")))
        require(version(order)==task["g1"],"order drift")
        outputs = dict(draft=task["draft"])
        outputs.update({label:v["record"]["product"] for label,v in task["rows"].items()})
        index[name] = {}
        for label,doc in outputs.items():
            item = dict(order=order,document=doc)
            ref = version(item)[:16]
            require(packets.setdefault(ref,item)==item,"ambiguous packet")
            index[name][label] = ref
    return packets,index


def analysis(root,items,index):
    reports = [decode(read(root/("reading-"+s+".json"))) for s in ("a","b")]
    for votes in reports:
        require(votes.keys()==items.keys() and all(set(v)=={"finding","reason"} and
                v["finding"] in ("yes","no","uncertain") and type(v["reason"]) is str
                and v["reason"].strip() for v in votes.values()),"incomplete independent reading")
    return dict(packets=version(items),reports=[version(r) for r in reports],items={
        k:{label:dict(item=ref,findings=[r[ref]["finding"] for r in reports])
           for label,ref in by_label.items()} for k,by_label in index.items()})


if __name__=="__main__":
    option,path = sys.argv[1:]
    require(option in ("packets","check"),"unknown option")
    root = Path(path)
    items,index = packets(decode(read(root/"writing.json")))
    sys.stdout.buffer.write(encode(items if option=="packets" else analysis(root,items,index)))
