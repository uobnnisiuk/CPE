"""Isolated instruction study on the same E174 product and E176 level-4 hint."""
from pathlib import Path
import sys
from cpe.plant import decode, encode, read, require, save_new
from cpe.studio.operating import condition
from cpe.studio.work import content
from cpe.studio.workshop import combine
from cross_capacity176 import HEAD, MAXIMUM, SEEDS, TARGET, baseline, prompts
from cross_e108 import trial

STYLES = ("plain","work","trait","phase")


def study(folder, saved=None):
    order, base = baseline()
    support = dict(prompts(order,base))["4"]

    def assemble(reply):
        body = reply if reply.lstrip().startswith(HEAD.rstrip()) else HEAD + reply
        return content(combine(base,TARGET,content(body,order)),order)

    output = {}
    for seed in SEEDS:
        for style in (STYLES if seed==SEEDS[0] else STYLES[::-1]):
            name = style+str(seed)
            entry = folder/name
            msg = condition(style,"repair",support)
            if saved is not None:
                old = saved[name]
            else:
                old = decode(read(entry)) if entry.exists() else None
            if saved is not None or entry.exists():
                require(type(old) is dict,"missing diagnosis")
            row = trial(encode(order),name,(msg,seed),old,maximum=MAXIMUM,assemble=assemble,
                        record_unusable=True,arm="baseunit")
            if old is None:
                save_new(entry,encode(row))
                print(name,row["output"],flush=True)
            else:
                require(encode(row)==encode(old),"different response")
            output[name] = row
    return output


def checked(path):
    raw = read(path)
    saved = decode(raw)
    require(type(saved) is dict and raw==encode(study(path.parent,saved)), "changed record")
    return saved


if __name__=="__main__":
    action, path = sys.argv[1:]
    p = Path(path)
    if action=="run":
        p.mkdir(mode=0o700,parents=True,exist_ok=True)
        if not (p/"pilot.json").exists():
            save_new(p/"pilot.json",encode(study(p)))
        checked(p/"pilot.json")
    elif action=="check":
        sys.stdout.buffer.write(encode(checked(p)))
    else:
        raise ValueError(action)
