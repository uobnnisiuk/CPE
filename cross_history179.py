"""Post-seal G2 second translation: swap instruction and previous unsat observation."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio.operating import TRAIT, EXECUTION
from cross_e108 import trial
from cross_plot177 import project
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts

ROOT = Path("records/e179")


def plans():
    histories, rest = {}, None
    prefixes = {"trait":TRAIT, "phase":EXECUTION}
    for style,prefix in prefixes.items():
        order,_,calls = receipts(ROOT,"base"+style+"b","g2")
        step = calls[3]
        require(step["seed"]==86 and step["node"]=="constraints"
                and step["maximum"]==1150,"different trial")
        message = step["message"]
        first, tail = message["text"].split("\n",1)
        require(first==prefix,"unexpected instruction")
        line, = [s for s in tail.splitlines() if s.startswith("Inconclusive attempt: ")]
        require(decode(line.partition(": ")[2].encode())["result"]["status"]=="unsat","history")
        histories[style] = line
        parts = tail.split(line)
        require(len(parts)==2 and (rest is None or rest==parts),"other differences")
        rest = parts
    histories["none"] = ""
    for prior,line in histories.items():
        for style,prefix in prefixes.items():
            msg = dict(message,text=prefix+"\n"+line.join(rest))
            yield prior+"-"+style,order,msg


def compare(folder, saved=None):
    rows = {}
    for name,order,msg in plans():
        path = folder/name
        old = (saved[name] if saved is not None else decode(read(path)) if path.exists() else None)
        if saved is not None or path.exists():
            require(type(old) is dict,"missing trial")
        def resolve(cell, response):
            from cpe.studio import smt
            def solve(source, engine):
                return cell.tool("L1",smt.DEVICE.spec,source,engine)
            return project(order,msg,solve)(response)
        row = trial(encode(order),name,(msg,86),old,arm="basetrans",record_unusable=True,
                    maximum=1150,projection=resolve)
        if old is None:
            save_new(path,encode(row))
            print(name,row["output"],flush=True)
        else:
            require(encode(old)==encode(row),"different trial")
        rows[name] = row
    return rows


def assess(rows,exam):
    from study_fidelity import coverage
    accepted = decode(snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])["g2.exam.json"])
    grades = {}
    for name,order,msg in plans():
        row = rows[name]
        _,_,calls = receipts(ROOT,"base"+name.split("-")[1]+"b","g2")
        step = calls[3]
        response, = [r["details"]["response"] for r in row["events"] if r["event"]=="Inference"]
        result = [r["details"]["result"] for r in row["events"] if r["event"]=="Tool"][-1]
        src = "".join("(declare-const "+k+" Int)\n" for k in order["fields"])+msg["start"]+response["text"]
        same = step["message"]==msg
        grades[name] = dict(same_input=same,same_output=step["response"]["text"]==response["text"],
                            semantics=coverage(order["fields"],accepted,dict(source=src,result=result),
                                               extended=True),
                            valid=bool(row["product"]) and
                            evaluate(order,row["product"],accepted)["verdict"]=="Pass")
    return grades


if __name__=="__main__":
    cmd,target,*args = sys.argv[1:]
    path = Path(target)
    if cmd=="run":
        path.mkdir(mode=0o700,parents=True,exist_ok=True)
        save_new(path/"history.json",encode(compare(path)))
    else:
        raw = read(path)
        rows = compare(path.parent,decode(raw))
        require(encode(rows)==raw,"different history")
        if cmd=="check":
            sys.stdout.buffer.write(raw)
        elif cmd=="assess":
            sys.stdout.buffer.write(encode(assess(rows,Path(args[0]))))
        else:
            raise ValueError(cmd)
