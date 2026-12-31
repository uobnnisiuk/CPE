"""After closure only. Compare intact consumers with and without source at commissioning."""
import ast
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e245")
HEAD = "def part_1(xs):\n"


def commission(order, draft, mode):
    msg = branching.instructions(order, draft)
    if mode=="whole":
        return msg
    if mode=="blind":
        shown = "\nCurrent version:\n"+draft["text"]
        require(msg["text"].count(shown)==1,"source control")
        msg["text"] = msg["text"].replace(shown,"")
    _,rest = msg["text"].split("Do not mutate input.",1)
    task = ("Write only def part_1(xs): to prepare the original input for the installed functions. "
            "Each function will use the return value as its input before running its existing body. "
            "Do not call those functions. Do not mutate input.")
    return dict(format="python",start=HEAD,text=task+rest+"\nOnly the body of part_1 remains.")


def connect(order, draft, raw):
    source = raw if raw.lstrip().startswith(HEAD.rstrip()) else HEAD+raw
    helper = content(source,order)
    try:
        body = ast.parse(helper).body
    except (SyntaxError,ValueError,RecursionError):
        body = []
    require(len(body)==1 and isinstance(body[0],ast.FunctionDef)
            and body[0].name=="part_1","unusable draft")
    prior = draft["text"]
    require("part_1" not in prior and
            {node.name for node in ast.parse(prior).body}=={api["name"] for api in order["api"]},
            "expected unconnected consumers")
    for api in order["api"]:
        start = "def "+api["name"]+"(xs):\n"
        require(prior.count(start)==1,"unrecognized interface")
        prior = prior.replace(start,start+"    xs = part_1(xs)\n")
    return content(helper+"\n"+prior,order)


def run(folder,old=None):
    out = {}
    for suffix in "ab":
        order,book,calls = receipts(ROOT,"baseunit"+suffix,"q1")
        draft = book["attempts"][0]
        _,independent,other = receipts(ROOT,"basealone"+suffix,"q1")
        call = calls[1]
        require(draft["text"]==independent["attempts"][0]["text"] and
                (call["seed"],call["maximum"])==(other[1]["seed"],other[1]["maximum"])
                and call["maximum"]==1600,"different opportunities")
        modes = ("whole","blind","source")
        for mode in modes if suffix=="a" else reversed(modes):
            key = mode+"-"+suffix
            path = folder/key
            msg = commission(order,draft,mode)
            def assemble(raw):
                return connect(order,draft,raw)
            prior = old[key] if old is not None else decode(read(path)) if path.exists() else None
            if old is not None or path.exists():
                require(isinstance(prior,dict) and isinstance(prior.get("record"),dict)
                        and prior["record"].get("events"),"missing recording")
            start = cpu()
            row = trial(encode(order),key,(msg,call["seed"]),prior and prior["record"],
                        record_unusable=True,maximum=1600,
                        assemble=None if mode=="whole" else assemble,arm="baseunit")
            entry = dict(record=row,commission=version(msg),base=version(draft["text"]),
                         cpu_ns=prior["cpu_ns"] if prior else cpu()-start)
            out[key] = entry
            if prior is None:
                save_new(path,encode(entry))
                print(key,flush=True)
    require(old is None or encode(out)==encode(old),"changed product")
    return out


def assess(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    pins = decode(read(ROOT/"results.json"))["criteria"]
    bank = decode(snapshot(private/"e245/exam",pins)["q1.exam.json"])
    grades = {}
    for suffix in "ab":
        texts = {k:v["record"]["product"] for k,v in rows.items() if k.endswith("-"+suffix)}
        for style in ("unit","alone"):
            order,book,_ = receipts(ROOT,"base"+style+suffix,"q1")
            texts["initial-"+suffix] = book["attempts"][0]["text"]
            texts[style+"-"+suffix] = book["attempts"][1]["text"]
        for key,text in texts.items():
            s = outcomes(order,text,bank)
            grades[key] = len(s) if s is not None else None
    return grades


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    folder = Path(path)
    if action=="run":
        folder.mkdir(exist_ok=True)
        save_new(folder/"follow.json",encode(run(folder)))
    else:
        data = decode(read(folder))
        require(action in ("check","assess") and isinstance(data,dict),"no recording")
        checked = run(folder.parent,data)
        sys.stdout.buffer.write(encode(checked if action=="check" else assess(checked,Path(args[0]))))
