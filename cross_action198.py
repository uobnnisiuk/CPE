"""One optional edit or replacement on the E194 public conflicts. No grade at selection."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import design, finite, links
from cpe.studio.instruments import compact
from cross_demand194 import instruction, opportunities, trial


def prompt(order,problem,source):
    msg = instruction(order,problem,source,None)
    fields = msg["schema"]["properties"]
    if problem["action"]=="review":
        fields["extra"] = dict(type="string")
        more = (" Can a subset of these checks cover the request exactly? If yes, return "
                "an empty string in extra. If an obligation is missing or needs changing, "
                "retain applicable checks, turn off any wrong ones and supply exactly one "
                "additional Python boolean expression in extra. Use only field variables "
                +compact(order["fields"])+", arithmetic, comparisons and logic. The expression "
                "must hold together with all the retained checks. No markdown or assignment.")
    else:
        fields["row"]["enum"].append(-1)
        fields["new"] = dict(type="array",items=dict(type="integer"))
        more = (" If any listed candidate meets the request, use its index and return [] in "
                "new. If all are wrong, choose row -1 and construct one new integer list "
                "in new in field order "+compact(order["fields"])+".")
    msg["schema"] = links.format_object(fields)
    msg["text"] = msg["text"].replace(" Give a concrete reason",more+" Give a concrete reason",1)
    return msg


def action(order,problem,msg,raw):
    data = links.read_reply(raw,msg["schema"]["properties"])
    if not data:
        return None
    if problem["action"]=="review":
        keys = problem["flags"]
        if not all(type(data[k]) is bool for k in keys) or type(data["extra"]) is not str:
            return None
        kept = [k for k in keys if data[k]]
        extra = data["extra"].strip()
        if not (kept or extra):
            return None
        return dict(kept=kept,extra=extra)
    i,values = data["row"],data["new"]
    if type(i) is not int or type(values) is not list:
        return None
    if i==-1:
        if len(values)!=len(order["fields"]) or not all(type(v) is int for v in values):
            return None
        row = compact(dict(zip(order["fields"],values,strict=True)))
        if design.read_design(order,row) and values not in problem["rows"]:
            return dict(row=values,new=True)
    elif not values and 0<=i<len(problem["rows"]):
        return dict(row=problem["rows"][i],new=False)
    return None


def predicate(order,expr):
    # Reject multiline/injected definitions. Parsing, validation and execution
    # of a proposal stay in the existing restricted worker.
    if not expr or len(expr)>600 or any(c in expr for c in "\r\n#;:\\"+"\x00") or "<|" in expr:
        return None
    return {"probe.py":"def probe(xs):\n"+finite.unpack(order["fields"])+"    return ("+expr+")\n"}


def run(root,saved=None):
    out = {}
    for key,order,seed,problem,source in opportunities():
        msg = prompt(order,problem,source)
        path = root/key
        record = saved[key]["call"] if saved is not None else decode(read(path)) if path.exists() else None
        require(type(record) is dict or (saved is None and not path.exists()),"missing receipt")
        row = trial(encode(order),key,(msg,seed),record,maximum=260,arm="baseunit",record_unusable=True)
        if record is None:
            save_new(path,encode(row))
            print(key,row["input"],row["output"],flush=True)
        out[key] = dict(call=row,action=action(order,problem,msg,row["product"]))
    require(len(out)==7 and (saved is None or encode(out)==encode(saved)),"changed diagnosis")
    return out


if __name__=="__main__":
    op,place = sys.argv[1:]
    root = Path(place)
    if op=="run":
        root.mkdir(mode=0o700,exist_ok=True)
        save_new(root/"sessions.json",encode(run(root)))
    else:
        require(op=="check","unknown operation")
        sys.stdout.buffer.write(encode(run(root.parent,decode(read(root)))))
