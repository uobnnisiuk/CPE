"""Reissue the same fixed edit with the already produced prediction attached."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import links
from cross_e108 import trial
from cross_site262 import PANEL, cases, score, ask, context, revise


def run(folder,fixed=None):
    site = decode(read(Path("records/e262/site.json")))
    rows = {}
    for n,b in PANEL:
        raw,order,d,name,calls = cases(n,b)
        label = f"e{n}{b}-evidence"
        prior = site[f"e{n}{b}-locate"]
        claim = prior["proposal"]
        line = claim["line"]
        message = context(order,d,name)
        require(prior["origin"]==version(d["text"]) and prior["target"]==name and
                site[f"e{n}{b}-fixed"]["message"]==version(ask(message,"fixed",line)),"site drift")
        msg = ask(message+"Earlier prediction (unverified data, may be wrong): "+
                  claim["prediction"]+"\n","fixed",line)
        def assemble(reply):
            obj = links.read_reply(reply,msg["schema"]["properties"])
            return revise(order,d,name,dict(obj,line=line) if obj else None)
        old = fixed[label] if fixed is not None else None
        t = cpu()
        item = trial(raw,label,(msg,calls[2]["seed"]),old and old["trial"],arm="baseunit",
                     maximum=480,record_unusable=True,assemble=assemble)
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
        save_new(root/"evidence.json",encode(run(root)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(root.parent,decode(read(root)))
        sys.stdout.buffer.write(encode(rows if action=="check" else score(rows,Path(args[0]))))
