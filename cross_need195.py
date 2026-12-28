"""Select a method on known conflicts. No access to decisions or grades here."""
from pathlib import Path
import json
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import links
from cpe.studio.instruments import compact
from cpe.studio.retrieval import CAPABILITIES, PIN, search
from cross_demand194 import CATALOG, opportunities, selector, trial


def prompt(order,problem,arm):
    require(version(CAPABILITIES)==PIN,"changed applications")
    if arm=="query":
        msg = ("What information is missing to resolve this conflict? Give at most six "
               "English search terms for a general technique, no domain names or numbers. "
               "Use none if existing information suffices. Data only.\nOriginal: "+compact(order)+
               "\nProblem: "+compact(problem))
        return dict(format="json",text=msg.replace("<|","< |"),
                    schema=links.format_object(dict(query=dict(type="string"))))
    require(arm in ("function","reverse"),"unknown inventory")
    msg = selector(order,problem)
    old = compact({k:v["topic"] for k,v in CATALOG.items()})
    keys = list(CAPABILITIES)
    if arm=="reverse":
        keys.reverse()
    cards = json.dumps({k:CAPABILITIES[k] for k in keys},separators=(",",":"))
    require(msg["text"].count(old)==1,"selector drift")
    msg["text"] = msg["text"].replace(old,cards,1)
    msg["schema"] = links.format_object(dict(method=dict(type="string",enum=keys+["none"])))
    return msg


def run(path,saved=None):
    out = {}
    for i,(key,order,seed,problem,_) in enumerate(opportunities()):
        rows = out[key] = {}
        arms = ("function","reverse","query")
        for arm in arms[i%3:]+arms[:i%3]:
            place = path/(key+"-"+arm)
            old = saved[key][arm]["call"] if saved is not None else decode(read(place)) if place.exists() else None
            require(type(old) is dict or (saved is None and not place.exists()),"missing receipt")
            row = trial(encode(order),place.name,(prompt(order,problem,arm),seed+1),old,
                        maximum=40,arm="baseunit",record_unusable=True)
            if old is None:
                save_new(place,encode(row))
                print(key,arm,row["input"],row["output"],flush=True)
            field = "query" if arm=="query" else "method"
            answer = links.read_reply(row["product"],[field])
            value = answer and answer[field]
            data = rows[arm] = dict(call=row,reply=value,revision=PIN)
            if arm=="query":
                hit = data["search"] = search(value,CAPABILITIES)
                data["method"] = hit["chosen"]
            else:
                data["method"] = value if isinstance(value,str) and value in CATALOG else None
    require(len(out)==7 and (saved is None or encode(saved)==encode(out)),"different readings")
    return out


if __name__=="__main__":
    command,place = sys.argv[1:]
    path = Path(place)
    if command=="run":
        path.mkdir(mode=0o700,exist_ok=True)
        save_new(path/"selection.json",encode(run(path)))
    else:
        require(command=="check","unknown command")
        sys.stdout.buffer.write(encode(run(path.parent,decode(read(path)))))
