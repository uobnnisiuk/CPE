"""Known case only. Can 4B select a time horizon when actual predictions diverge?"""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import instruments, links
from cross_e108 import trial
from study_relations205 import material

BASE = Path("records/e207")
LABEL = "e205-q3-b"


def run(root,archive=None):
    order,book = material(205,"q3","b",None)
    row = decode(read(BASE/"plans.json"))[LABEL]["filter"]
    span = decode(read(BASE/"span.json"))[LABEL]
    sample = span["witness"]
    products = dict(prior=row["text"],peak=span["alternative"],
                    hold=book[row["parent"]-1]["text"])
    require(len(set(products.values()))==3 and version(products["prior"])==span["source"],"controls")
    results = {}
    for seed in (71,83):
        for sequence in ("prior","peak"):
            lookup = dict(A=sequence,B="peak" if sequence=="prior" else "prior",hold="hold")
            for show in (False,True):
                label = f'{seed}-{sequence}-'+("observe" if show else "source")
                msg = ("Choose which implementation to use for this order. Both A and B meet "
                       "the supplied examples. Decide by the original requirements. If neither "
                       "is justified, choose hold. Return JSON key choice only. Order data:\n"+
                       instruments.compact(order)+"\nA:\n"+products[lookup["A"]]+
                       "\nB:\n"+products[lookup["B"]])
                if show:
                    msg += "\nObserved executions, not expected answers:\n"+instruments.compact(
                        dict(xs=sample["input"],rain_totals=sample["history"],
                             record_hours={k:sample[lookup[k]] for k in ("A","B")}))
                fields = dict(choice=dict(type="string",enum=list(lookup)))
                request = dict(format="json",text=msg,schema=links.format_object(fields))
                dest = root/label
                past = archive[label]["call"] if archive is not None else decode(read(dest)) if dest.exists() else None
                def choose(answer):
                    selected = links.read_reply(answer,["choice"])
                    require(selected and selected["choice"] in lookup,"choice")
                    return products[lookup[selected["choice"]]]
                result = trial(encode(order),label,(request,seed),past,arm="baseunit",
                               maximum=80,assemble=choose)
                if past is None:
                    save_new(dest,encode(result))
                    print(label,result["input"],result["output"],flush=True)
                results[label] = dict(used=next(k for k,v in products.items() if v==result["product"]),
                                      call=result)
    require(archive is None or archive==results,"trial drift")
    return results


if __name__=="__main__":
    mode,path = sys.argv[1:]
    location = Path(path)
    if mode=="run":
        location.mkdir(exist_ok=True)
        save_new(location/"sessions.json",encode(run(location)))
    else:
        require(mode=="check","mode")
        sys.stdout.buffer.write(encode(run(location.parent,decode(read(location)))))
