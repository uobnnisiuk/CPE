"""Remake the same disputed function without disclosing the original draft or its examples."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import components, workshop
from cpe.studio.work import content
from cross_e108 import trial
from cross_site262 import PANEL, cases, score


def run(folder,fixed=None):
    rows = {}
    for n,b in PANEL:
        raw,order,d,name,calls = cases(n,b)
        label = f"e{n}{b}-fresh"
        msg = components.commission(order,name,"front")
        def assemble(reply):
            body = content(msg["start"]+reply,order)
            return content(workshop.combine(d,name,body),order)
        old = fixed[label] if fixed is not None else None
        t = cpu()
        item = trial(raw,label,(msg,calls[2]["seed"]),old and old["trial"],arm="baseunit",
                     maximum=900,record_unusable=True,assemble=assemble)
        ticks = old["cpu_ns"] if old else cpu()-t
        rows[label] = dict(message=version(msg),origin=version(d["text"]),target=name,
                           trial=item,cpu_ns=ticks)
        if not old:
            save_new(folder/label,encode(rows[label]))
            print(label,flush=True)
    require(fixed is None or encode(fixed)==encode(rows),"changed comparison")
    return rows


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    root = Path(path)
    if action=="run":
        root.mkdir(mode=0o700)
        save_new(root/"fresh.json",encode(run(root)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(root.parent,decode(read(root)))
        sys.stdout.buffer.write(encode(rows if action=="check" else score(rows,Path(args[0]))))
