"""Follow-up only. Reverse both listings and measure a uniform alternative separately."""
import json
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import links
from cpe.studio.instruments import compact
from cross_demand194 import CATALOG, PIN, decision, instruction, opportunities, selector, trial


def reversed_titles(order,problem):
    msg = selector(order,problem)
    titles = {k:v["topic"] for k,v in CATALOG.items()}
    old = compact(titles)
    alt = json.dumps(dict(reversed(list(titles.items()))),separators=(",",":"))
    require(msg["text"].count(old)==1 and old!=alt,"title drift")
    msg["text"] = msg["text"].replace(old,alt,1)
    msg["schema"] = links.format_object(dict(method=dict(type="string",enum=[*reversed(titles),"none"])))
    return msg


def replay(path,saved=None):
    rows = {}
    for key,order,seed,problem,source in opportunities():
        data = rows[key] = dict(catalog=PIN)
        for label,msg,at,limit in (
            ("reverse",reversed_titles(order,problem),seed+1,40),
            ("branches",instruction(order,problem,source,"branches"),seed,260)
        ):
            target = path/(key+"-"+label)
            record = saved[key][label] if saved is not None else decode(read(target)) if target.exists() else None
            require(type(record) is dict or (saved is None and not target.exists()),"missing receipt")
            row = data[label] = trial(encode(order),target.name,(msg,at),record,
                                     maximum=limit,arm="baseunit",record_unusable=True)
            if record is None:
                save_new(target,encode(row))
                print(key,label,row["input"],row["output"],flush=True)
        data["selection"] = links.read_reply(data["reverse"]["product"],["method"])
        data["decision"] = decision(problem,data["branches"]["product"])
    require(len(rows)==7 and (saved is None or encode(saved)==encode(rows)),"changed follow-up")
    return rows


if __name__=="__main__":
    op,place,*extra = sys.argv[1:]
    root = Path(place)
    if op=="run":
        require(not extra,"unexpected parameter")
        root.mkdir(mode=0o700,exist_ok=True)
        save_new(root/"titles.json",encode(replay(root)))
    elif op=="check":
        require(not extra,"unexpected parameter")
        sys.stdout.buffer.write(encode(replay(root.parent,decode(read(root)))))
    else:
        require(op=="assess" and len(extra)==1,"unknown operation")
        from study_demand194 import score
        rows = {k:dict(plain_decision=v["decision"],read_decision=v["decision"])
                for k,v in decode(read(root)).items()}
        result = {k:r["read"] for k,r in score(rows,Path(extra[0])).items()}
        sys.stdout.buffer.write(encode(result))
