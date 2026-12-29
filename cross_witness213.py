"""Post-release replication of the E208 choice with E211 public-input enumeration."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import bridge, instruments, links
from cross_e108 import trial
from cross_follow213 import ARM, ROOT
from study_outcome import receipts
from study_witness211 import compare


def contrast():
    order,book,_ = receipts(ROOT,ARM,"q1")
    prior = book["attempts"][2]
    job = bridge.opportunity(order,prior)
    other, = decode(read(ROOT/"follow.json"))["trials"]
    require(other["selected"]==4 and other["screen"]["verdict"]=="Pass"
            and book["diagnostic"]["verdict"]=="Pass","no public tie")
    pair = [book["current"],other["text"]]
    values = list(dict.fromkeys(x for ex in job["examples"] for x in ex["xs"]))
    observations = {k:compare(job,pair,alphabet) for k,alphabet in
                    (("first",values[:2]),("lowest",sorted(values)[:2]))}
    sample = next(v["witness"] for v in observations.values() if v["witness"])
    return order,job,pair,prior["text"],observations,sample


def run(root,archive=None):
    order,job,pair,parent,observed,sample = contrast()
    rows = {}
    target = job["target"]
    for seed in (71,83):
        for first in (0,1):
            products = dict(A=pair[first],B=pair[1-first],hold=parent)
            for show in (False,True):
                key = f'{seed}-{first}-'+("observe" if show else "source")
                msg = ("Choose which implementation to use for this order. Both A and B meet "
                       "the supplied examples. Decide by the original requirements. If neither "
                       "is justified, choose hold. Return JSON key choice only. Order data:\n"+
                       instruments.compact(order)+"\nA:\n"+products["A"]+"\nB:\n"+products["B"])
                if show:
                    data = dict(sample)
                    if first:
                        column = sample[target]
                        data[target] = dict(A=column["B"],B=column["A"])
                    msg += "\nObserved executions, not expected answers:\n"+instruments.compact(data)
                fields = dict(choice=dict(type="string",enum=list(products)))
                request = dict(format="json",text=msg,schema=links.format_object(fields))
                dest = root/key
                past = archive["rows"][key] if archive is not None else decode(read(dest)) if dest.exists() else None
                def choose(answer):
                    decision = links.read_reply(answer,["choice"])
                    require(decision and decision["choice"] in products,"choice")
                    return products[decision["choice"]]
                start = cpu()
                result = trial(encode(order),key,(request,seed),past and past["call"],arm="baseunit",
                               maximum=80,assemble=choose)
                elapsed = past["cpu_ns"] if past else cpu()-start
                output = result["product"]
                rows[key] = dict(cpu_ns=elapsed,used="hold" if output==parent else pair.index(output),call=result)
                if not past:
                    save_new(dest,encode(rows[key]))
                    print(key,result["input"],result["output"],flush=True)
    report = dict(observations=observed,rows=rows)
    require(archive is None or report==archive,"observation drift")
    return report


if __name__=="__main__":
    mode,path = sys.argv[1:]
    location = Path(path)
    if mode=="run":
        location.mkdir(exist_ok=True)
        save_new(location/"sessions.json",encode(run(location)))
    else:
        require(mode=="check","mode")
        sys.stdout.buffer.write(encode(run(location.parent,decode(read(location)))))
