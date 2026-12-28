"""Post-seal equipment diagnosis. No connection to production or shipping."""
from pathlib import Path
import sys
from cpe.plant import decode, digest, encode, read, require, save_new
from cpe.studio import smt, instruments as io
from cpe.studio.design import read_design
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts

ROOT = Path("records/e177")
MODES = ("basetrans","midtrans","largetrans")
# Derived for this historical order from the four movements, not from any exam.
MATH = dict(route="solve", meaning="ne, se, sw, nw count steps in the four legs.",
            relations=("Each of ne, se, sw, nw is between 1 and 9 inclusive. "
                       "Closure requires 2*ne + se = 3*sw + nw and ne + 3*nw = 2*se + sw. "
                       "Width is 2*ne + se, between 14 and 21 inclusive. "
                       "Height is 2*se + sw, between 12 and 17 inclusive."))


def plans(mode):
    grades = decode(read(ROOT/"results.json"))
    require(digest(read(ROOT/(mode+".zip")))==grades["archives"][mode], "sealed run")
    order, _, calls = receipts(ROOT,mode,"f2")
    step = calls[2]
    require(calls[1]["node"]=="roles" and step["node"]=="constraints"
            and step["maximum"]==1150 and step["seed"]==73, "different plan")
    msg = step["message"]
    field = "Fallible design notes: "
    original = field+io.compact(decode(calls[1]["response"]["text"].encode()))+"\n"
    require(msg["text"].count(original)==1, "different mapping")
    for label, notes in (("omit",""), ("math",field+io.compact(MATH)+"\n")):
        yield label,order,dict(msg, text=msg["text"].replace(original,notes))


def project(order, msg, solve):
    def proposal(response):
        declarations = "".join("(declare-const "+k+" Int)\n" for k in order["fields"])
        require(msg["text"].endswith(declarations), "fields")
        source = declarations+msg["start"]+response
        result = solve(source,"default")
        if result["status"]=="unknown":
            result = solve(source,"simple")
        candidate = ""
        if result["status"]=="sat":
            text = encode({k:result["model"][k] for k in order["fields"]}).decode()
            if read_design(order,text):
                candidate = text
        return candidate
    return proposal


def compare(folder, saved=None):
    rows = {}
    shared = {}
    for mode in MODES:
        rows[mode] = {}
        for label,order,msg in plans(mode):
            require(msg==shared.setdefault(label,msg), "unmatched prompt")
            name = mode+"-"+label
            path = folder/name
            existing = (saved[mode][label] if saved is not None else
                        decode(read(path)) if path.exists() else None)
            if saved is not None or path.exists():
                require(type(existing) is dict, "missing reply")
            def resolve(cell, response):
                def solve(source, engine):
                    return cell.tool("L1",smt.DEVICE.spec,source,engine)
                return project(order,msg,solve)(response)
            row = trial(encode(order),name,(msg,73),existing,arm=mode,record_unusable=True,
                        maximum=1150,projection=resolve)
            if existing is None:
                save_new(path, encode(row))
                print(name,row["output"],flush=True)
            else:
                require(encode(row)==encode(existing), "diagnostic replay")
            rows[mode][label] = row
    return rows


def checked(path):
    raw = read(path)
    data = decode(raw)
    require(type(data) is dict and raw==encode(compare(path.parent, data)), "different run")
    return data


def assess(path, exam):
    rows = checked(path)
    tests = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    order = decode(read(Path("examples/e177/f2.json")))
    return {m:{label:bool(v["product"]) and evaluate(
        order,v["product"],decode(tests["f2.exam.json"]))["verdict"]=="Pass"
        for label,v in sub.items()} for m,sub in rows.items()}


if __name__=="__main__":
    cmd, target, *more = sys.argv[1:]
    path = Path(target)
    if cmd=="run":
        path.mkdir(mode=0o700,parents=True,exist_ok=True)
        if not (path/"plot.json").exists():
            save_new(path/"plot.json",encode(compare(path)))
        checked(path/"plot.json")
    elif cmd=="check":
        sys.stdout.buffer.write(encode(checked(path)))
    elif cmd=="assess":
        sys.stdout.buffer.write(encode(assess(path,Path(more[0]))))
    else:
        raise ValueError(cmd)
