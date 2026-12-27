"""Exact textual reproduction only. The QA ballots are unavailable to the generator."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, save_new
from cpe.studio.use import compose
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e164")


def cases():
    mode = "redirectuse"
    order, _, calls = receipts(ROOT,mode,"m1")
    initial, note, last = calls[0],calls[6],calls[7]
    require(initial["node"]=="draft" and last["node"]=="fresh" and
            initial["maximum"]==last["maximum"]==840 and last["seed"]==78,"wrong prefix")
    opinion = decode(note["response"]["text"].encode())
    full = compose(order,opinion["effect"],"")
    require(full==last["message"] and opinion["action"]=="replace","not a retry")
    intro = "\nA possible user difficulty (fallible, verify against the request): "
    line = intro+opinion["effect"]
    require(full["text"].count(line)==1,"unclear omission")
    return order,{"original":full,"omit":dict(full,text=full["text"].replace(line,"")),
                  "direct":initial["message"]}


def generate(old=None):
    order,plans = cases()
    result = {}
    for key,msg in plans.items():
        result[key] = trial(encode(order),key,(msg,78),None if old is None else old[key],
                            maximum=840,record_unusable=True)
        if old is None:
            print(key,"finished",flush=True)
    return result


def study(rows):
    require(generate(rows)==rows,"replay mismatch")
    order,data,_ = receipts(ROOT,"redirectuse","m1")
    archive = decode(read(ROOT/"results.json"))["archives"]["redirectuse"]
    require(digest(read(ROOT/"redirectuse.zip"))==archive and data["attempts"][3]["text"]==data["current"],
            "changed reference")
    return dict(rows=rows,same_text={k:v["product"]==data["current"] for k,v in rows.items()})


if __name__=="__main__":
    cmd,path,*args = sys.argv[1:]
    path = Path(path)
    if cmd=="generate":
        require(not args and not path.exists(),"new run only")
        save_new(path,encode(generate()))
    elif cmd=="report":
        save_new(Path(args[0]),encode(study(decode(read(path)))))
    else:
        require(cmd=="check","command")
        sys.stdout.buffer.write(encode(study(decode(read(path))["rows"])))
