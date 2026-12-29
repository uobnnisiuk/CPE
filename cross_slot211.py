"""Fresh direct controls at exactly the seed of each local repair; no new hints."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cross_capacity211 import assess, plan, trial


def collect(root,records=None):
    results = {}
    for size in ("base","large"):
        for n in (210,209):
            k = f"{n}-{size}-fresh"
            order,original,msg,assemble = plan(n,"direct")
            _,call,_,_ = plan(n,"local")
            require(call["maximum"]==original["maximum"],"limit")
            path = root/k
            saved = records[k] if records is not None else decode(read(path)) if path.exists() else None
            start = cpu()
            row = trial(encode(order),k,(msg,call["seed"]),saved and saved["call"],
                        record_unusable=True,maximum=call["maximum"],assemble=assemble,arm=size+"unit")
            elapsed = saved["cpu_ns"] if saved else cpu()-start
            require(type(elapsed) is int and elapsed>0,"CPU")
            results[k] = dict(call=row,cpu_ns=elapsed,request=version(msg))
            if not saved:
                save_new(path,encode(results[k]))
                print(k,row["input"],row["output"],row["wall_ns"],flush=True)
    require(records is None or results==records,"drift")
    return results


if __name__=="__main__":
    mode,file,*args = sys.argv[1:]
    path = Path(file)
    if mode=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"sessions.json",encode(collect(path)))
    else:
        require(mode in ("check","assess"),"mode")
        data = collect(path.parent,decode(read(path)))
        if mode=="assess":
            data = {k:v for k,v in assess(data,Path(args[0])).items() if k in data}
        sys.stdout.buffer.write(encode(data))
