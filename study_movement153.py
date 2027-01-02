"""After sealing only. Count movements on undisclosed cases, never expose their identities."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import linked_worker
from studio_evidence import criteria, snapshot
from study_outcome import receipts


def outcomes(order, source, cases):
    """One isolated batch per draft. A partial run cannot establish the missing results."""
    specs = [dict(name=a["name"],args=["xs"],uses=[],tests=cases[a["name"]])
             for a in order["api"]]
    total = sum(len(s["tests"]) for s in specs)
    answer = linked_worker.inspect(source,specs,observe=True)
    if answer["verdict"]=="Pass" and answer["checked"]==total:
        return set(range(1,total+1))
    if answer.get("failures") and answer["checked"]==total:
        failures = {i for i,_ in answer["failures"]}
        require(all(1<=i<=total for i in failures),"failure outside battery")
        return set(range(1,total+1))-failures
    return None


def study(root, exam):
    source = Path("examples")/root.name
    arms = decode(read(root/"results.json"))["arms"]
    requests = {r["key"]:read(source/(r["key"]+".json"))
                for r in decode(read(source/"manifest.json"))["orders"]}
    bank = snapshot(exam,criteria(source,requests))
    result, per_arm = {}, {}
    for mode, orders in arms.items():
        require(orders.keys()==requests.keys(),"order coverage")
        result[mode] = {}
        for key, row in orders.items():
            order,data,_ = receipts(root,mode,key)
            require(order==decode(requests[key]) and order["linkage"]=="dag/1","order drift")
            tests = decode(bank[key+".exam.json"])
            n = sum(map(len,tests.values()))
            history = {}
            summary = []
            for draft in data["attempts"] if data else []:
                index,base = draft["number"],draft["base"]
                grade = row["grades"]["trial"+str(index)]
                require(grade["product"]==digest(draft["text"].encode()),"unbound grade")
                now = outcomes(order,draft["text"],tests)
                prior = history[base] if base else None
                history[index] = now
                entry = dict(draft=index,base=base,selected=draft["selected"],
                             passed=None if now is None else len(now))
                if now is not None:
                    require(not grade["passed"] or len(now)==n,"inconsistent pass")
                    if prior is not None:
                        entry.update(gained=len(now-prior),lost=len(prior-now),kept=len(now & prior))
                if root.name in ("e162","e163","e165","e166"):
                    if now is not None and index>1 and history[1] is not None:
                        entry.update(since_first=dict(gained=len(now-history[1]),
                                                     lost=len(history[1]-now)))
                    per_arm[mode,key,index] = now
                summary.append(entry)
            result[mode][key] = dict(cases=n,trials=summary)
    if root.name=="e162":
        for key, row in result["planonly"].items():
            for item in row["trials"]:
                a,b = (per_arm.get((m,key,item["draft"])) for m in ("observedpair","planonly"))
                item["same_as_observedpair"] = a==b if a is not None and b is not None else None
    if root.name=="e166":
        for key, row in result["testinput"].items():
            for item in row["trials"]:
                a,b = (per_arm.get((m,key,item["draft"])) for m in ("replan","testinput"))
                item["same_as_replan"] = a==b if a is not None and b is not None else None
    return result


if __name__=="__main__":
    era = "e153" if len(sys.argv)==2 else sys.argv[2]
    require(era in ("e148","e153","e155","e158","e160","e162","e163","e165","e166","e168","e169","e170","e172","e174","e176","e190","e193","e196","e200","e202","e203","e205","e206","e208","e209","e210","e212","e213","e215","e216","e218","e220","e222","e224","e226","e228","e230","e232","e234","e236","e238","e239","e241","e243","e245","e247","e249","e251","e253","e255","e257","e259","e261","e263","e265","e267","e269","e271","e273"),"outside study")
    sys.stdout.buffer.write(encode(study(Path("records")/era,Path(sys.argv[1]))))
