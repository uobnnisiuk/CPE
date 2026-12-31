"""Remove presentation factors after freezing the operational condition."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import shape
from cpe.studio.instruments import compact
from cross_e108 import trial
from cross_input245 import ROOT, assess, receipts


def remove(msg,evidence,mode):
    text = msg["text"]
    if mode in ("minimal","structure"):
        data = "\nInstalled consumer code (data):\n"+compact(evidence["reads"])
        require(text.count(data)==1,"missing access evidence")
        text = text.replace(data,"").replace("Use the specification and reads","Use the specification")
    if mode in ("minimal","reads"):
        phrase = ("Output needed: a list of records. Their reads suggest "+
                  str(evidence["fields"])+" fields per record. ")
        require(text.count(phrase)==1,"missing shape hypothesis")
        text = text.replace(phrase,"").replace("Return only the records","Return only the converted input")
    return dict(msg,text=text)


def run(folder,old=None):
    out = {}
    original = decode(read(Path("records/e246/known.json")))
    for b in "ab":
        order,book,calls = receipts(ROOT,"basereclaim"+b,"q1")
        draft = book["attempts"][0]
        evidence = shape.handoff(order,draft)
        base = shape.prepare(order,draft,evidence)
        start = original["focus-"+b]
        require(start["commission"]==version(base) and version(draft["text"])==start["base"]
                and start["record"]["seed"]==calls[1]["seed"],"different opportunity")
        modes = ("minimal","reads","structure")
        for mode in modes if b=="a" else reversed(modes):
            key = mode+"-"+b
            msg = remove(base,evidence,mode)
            path = folder/key
            prior = old[key] if old is not None else decode(read(path)) if path.exists() else None
            if old is not None or path.exists():
                require(isinstance(prior,dict) and isinstance(prior.get("record"),dict)
                        and prior["record"].get("events"),"missing comparison")
            def assemble(reply):
                return shape.attach(order,draft,reply)
            tick = cpu()
            row = trial(encode(order),key,(msg,calls[1]["seed"]),prior and prior["record"],
                        record_unusable=True,maximum=calls[1]["maximum"],assemble=assemble,arm="baseunit")
            entry = dict(record=row,commission=version(msg),origin=version(start),
                         cpu_ns=prior["cpu_ns"] if prior else cpu()-tick)
            out[key] = entry
            if prior is None:
                save_new(path,encode(entry))
                print(key,flush=True)
    require(old is None or encode(out)==encode(old),"altered comparison")
    return out


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    folder = Path(path)
    if action=="run":
        folder.mkdir(exist_ok=True)
        save_new(folder/"removed.json",encode(run(folder)))
    else:
        data = decode(read(folder))
        require(action in ("check","assess") and isinstance(data,dict),"no recording")
        checked = run(folder.parent,data)
        sys.stdout.buffer.write(encode(checked if action=="check" else assess(checked,Path(args[0]))))
