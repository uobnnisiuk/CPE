"""Post-seal experiment on the final free decision only. No dispatch authority."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, save_new
from cpe.studio import design, workshop
from cpe.studio.lineage import Lineage
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts
from study_workshop import ordered

ROOT = Path("records/e179")
CLAUSE = " adopt installs the latest satisfying assignment directly."
INSTRUCTIONS = {
    "definition": CLAUSE,
    "choice": " finish submits Current v1 unchanged. adopt submits the solver's model instead. "
              "Compare both to the order. Solver success alone does not establish correctness.",
}


def situations():
    require(CLAUSE in design.MENU,"changed operation wording")
    for mode in ("basefreea","basefreeb"):
        for key in ("g1","g2","g3"):
            order, data, calls = receipts(ROOT,mode,key)
            require([c["node"] for c in calls]==["draft","next","roles","constraints","next"],
                    "unexpected path")
            step = calls[-1]
            msg = step["message"]
            fields = msg["schema"]["properties"]
            require("adopt" not in msg["text"] and step["maximum"]==320
                    and len(data["attempts"])==1 and data["current"]==data["first"],"different menu")
            result, = [n["value"]["result"] for n in ordered(Lineage(**data["trial_graph"]))
                       if n["kind"]=="formulation"]
            if "adopt" not in fields["action"]["enum"]:
                require(result["status"]!="sat","offer suppressed")
                continue
            require(result["status"]=="sat" and set(result["model"])==set(order["fields"]),
                    "missing offer")
            yield mode+"-"+key, order, step, data["current"], encode(result["model"]).decode()


def decide(message, response):
    return workshop.action_request(lambda *args:response, message["text"],
                                   message["schema"]["properties"],320)


def compare(folder, saved=None):
    rows = {}
    for label, order, step, current, witness in situations():
        variants = rows[label] = {}
        msg = step["message"]
        for name, addition in INSTRUCTIONS.items():
            plan = dict(msg,text=msg["text"]+addition)
            def project(cell,response):
                command = decide(plan,response)
                return witness if command and command["action"]=="adopt" else current
            path = folder/(label+"-"+name)
            old = (saved[label][name] if saved is not None else
                   decode(read(path)) if path.exists() else None)
            if saved is not None or path.exists():
                require(type(old) is dict,"missing replay")
            row = trial(encode(order),path.name,(plan,step["seed"]),old,maximum=320,
                        projection=project,arm="basetrans")
            if old is None:
                save_new(path,encode(row))
                print(path.name,row["output"],flush=True)
            else:
                require(encode(old)==encode(row),"changed diagnostic")
            variants[name] = row
    return rows


def assess(rows, exam):
    tests = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    results = {}
    for label, order, step, current, witness in situations():
        allowed = decode(tests[label.split("-")[-1]+".exam.json"])
        def passed(text):
            verdict = evaluate(order,text,allowed)["verdict"]
            require(verdict in ("Pass","Fail"),"inconclusive")
            return verdict=="Pass"
        row = results[label] = dict(current=passed(current),offer=passed(witness))
        def action(call,product):
            cmd = decide(call["message"],call["response"]["text"])
            return dict(action=cmd["action"] if cmd else None,passed=passed(product),
                        input=call["response"]["input"],output=call["response"]["output"])
        row["observed"] = action(step,current)
        for name, trial_record in rows[label].items():
            call, = [e["details"] for e in trial_record["events"] if e["event"]=="Inference"]
            row[name] = action(call,trial_record["product"])
    return results


if __name__=="__main__":
    cmd, location, *args = sys.argv[1:]
    path = Path(location)
    if cmd=="run":
        path.mkdir(mode=0o700,parents=True,exist_ok=True)
        save_new(path/"menu.json",encode(compare(path)))
    else:
        raw = read(path)
        rows = compare(path.parent,decode(raw))
        require(encode(rows)==raw,"diagnostic receipts")
        if cmd=="check":
            sys.stdout.buffer.write(raw)
        elif cmd=="assess":
            sys.stdout.buffer.write(encode(assess(rows,Path(args[0]))))
        else:
            raise ValueError(cmd)
