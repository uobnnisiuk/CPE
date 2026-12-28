"""After sealing, replace an unsuccessful first formula by its status on the first retry."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import instruments as io, smt
from cross_e108 import trial
from cross_plot177 import project
from studio_evidence import snapshot
from study_fidelity import coverage
from study_outcome import receipts
from study_workshop import Lineage, ordered

ROOT = Path("records/e182")


def plans():
    # At most one first retry per order. No selection on the second response or its quality.
    for key in ("j1","j2","j3","j4"):
        for mode in ("baseplaina","baseplainb","basescopea","basescopeb"):
            order,data,calls = receipts(ROOT,mode,key)
            if not data:
                continue
            models = [r["value"] for r in ordered(Lineage(**data["trial_graph"]))
                      if r["kind"]=="formulation"]
            if len(models)<2 or models[0]["result"]["status"] not in ("unsat","invalid"):
                continue
            second = [c for c in calls if c["node"]=="constraints"][1]
            msg = second["message"]
            prior = "Inconclusive attempt: "+io.compact(models[0])
            status = models[0]["result"]["status"]
            require(msg["text"].count(prior[:2900])==1 and second["maximum"]==1150,"retry contract")
            note = "Inconclusive attempt: "+io.compact(dict(result=dict(status=status)))
            text = msg["text"].replace(prior[:2900],note)
            yield key,mode,order,second,dict(msg,text=text),models[1]
            break


def run(folder,saved=None):
    output = {}
    for key,mode,order,step,msg,_ in plans():
        name = key+"-"+mode
        path = folder/name
        old = saved[name] if saved is not None else decode(read(path)) if path.exists() else None
        if saved is not None or path.exists():
            require(type(old) is dict,"incomplete sample")

        def resolve(cell,response):
            def invoke(source,engine):
                return cell.tool("L1",smt.DEVICE.spec,source,engine)
            return project(order,msg,invoke)(response)

        new = trial(encode(order),name,(msg,step["seed"]),old,arm="basetrans",
                    maximum=step["maximum"],projection=resolve,record_unusable=True)
        if old is None:
            save_new(path,encode(new))
            print(name,new["output"],flush=True)
        else:
            require(encode(new)==encode(old),"retry drift")
        output[name] = new
    return output


def compare(rows,exam):
    tests = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    report = {}
    for key,mode,order,step,msg,old in plans():
        name = key+"-"+mode
        row = rows[name]
        accepted = decode(tests[key+".exam.json"])
        response, = [r["details"]["response"] for r in row["events"] if r["event"]=="Inference"]
        result = [r["details"]["result"] for r in row["events"] if r["event"]=="Tool"][-1]
        fields = order["fields"]
        source = "".join("(declare-const "+k+" Int)\n" for k in fields)+msg["start"]+response["text"]
        def assess(evidence):
            record = coverage(fields,accepted,evidence,extended=True)
            alt = evidence["result"].get("alternative")
            return dict(record,alternative_valid=alt in accepted if alt is not None else None)
        report[name] = dict(original=assess(old),status_only=assess(dict(source=source,result=result)),
                            seed=row["seed"],input_delta=row["input"]-step["response"]["input"])
    return report


if __name__=="__main__":
    cmd,target,*args = sys.argv[1:]
    path = Path(target)
    if cmd=="run":
        path.mkdir(mode=0o700,parents=True,exist_ok=True)
        save_new(path/"memory.json",encode(run(path)))
    else:
        raw = read(path)
        rows = run(path.parent,decode(raw))
        require(encode(rows)==raw,"different retries")
        if cmd=="check":
            sys.stdout.buffer.write(raw)
        elif cmd=="assess":
            sys.stdout.buffer.write(encode(compare(rows,Path(args[0]))))
        else:
            raise ValueError(cmd)
