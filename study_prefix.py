"""Public library diagnostics after each tag's own replay. No examination data.

Case IDs are one-based within a function. A carried unit result is evidence for
that unchanged part only. The integrated worker may stop before testing it.
"""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, require, version
from cpe.studio.lineage import Lineage


def cases(ids, result):
    """Only the observe=True worker's failure vector accounts for checked cases."""
    n = result["checked"]
    require(type(n) is int and 0 <= n <= len(ids), "case count")
    if result["verdict"] == "Pass":
        require(n == len(ids) and not result["errors"] and not result.get("failures"), "partial pass")
        return set(ids), set()
    failures = result.get("failures")
    if result["verdict"] != "Fail" or not failures:
        return set(), set()  # no attribution for validation, isolation or outer worker failures
    positions = [index for index, detail in failures]
    require(all(type(i) is int and 1 <= i <= n for i in positions)
            and positions == sorted(set(positions)), "invalid case index")
    failed = {ids[i-1] for i in positions}
    return set(ids[:n])-failed, failed


def changes(previous, passed, failed):
    return dict(passed=sorted(passed), retained=sorted(previous & passed),
                now_failed=sorted(previous & failed), now_unknown=sorted(previous-passed-failed))


def transitions(order, rows, graph):
    ids = {a["name"]:[a["name"]+"."+str(i+1) for i in range(len(a["tests"]))]
           for a in order["api"]}
    all_ids = [i for group in ids.values() for i in group]
    previous, integrated, report = set(), set(), []
    for row in rows:
        passed, failed, verdicts = set(), set(), {}
        for name, group in ids.items():
            check = graph.get(row["checks"][name])
            require(check["kind"]=="unit_test" and check["parents"]==[row["parts"][name]],"unit binding")
            verdicts[name] = check["value"]["verdict"]
            p,f = cases(group,check["value"])
            passed.update(p)
            failed.update(f)
        good,bad = cases(all_ids,row["screen"])
        report.append(dict(round=row["number"], tested=row["made"], component=verdicts,
                           units=changes(previous,passed,failed), public=row["screen"]["verdict"],
                           integrated=changes(integrated,good,bad)))
        previous,integrated = passed,good
    return report


def load(base, mode):
    jobs = {}
    with ZipFile(base/(mode+".zip")) as z:
        for file in z.namelist():
            if "/" in file or not file.endswith(".json"):
                continue
            ticket = decode(z.read(file))
            key = ticket["key"]
            root = key+"/runs/job/"
            order = z.read(key+"/input.json")
            manifest = z.read(root+"manifest.json")
            require(ticket["mode"]==mode and file==key+".json" and key not in jobs
                    and digest(order)==ticket["attachment"] and digest(manifest)==ticket["manifest"],
                    "receipt binding")
            hashes = decode(manifest)

            def checked(name):
                raw = z.read(root+name)
                require(digest(raw)==hashes[name],"changed production record")
                return raw

            objective = decode(checked("objective.json"))
            events = [decode(line) for line in checked("events.jsonl").splitlines()]
            work = decode(checked("g3.json"))["material"] or {}
            graph = Lineage(**work.get("trial_graph",{}))
            graph.check()
            rows = work.get("attempts",[])
            history = work.get("workspace",{}).get("history",[])
            stop = next((r["observation"] for r in history if r["operation"]=="stop"),None)
            jobs[key] = dict(order=digest(order), limits=objective["limits"], model=objective["installation"],
                             stop=stop, rows=rows, events=events,
                             cases=transitions(decode(order),rows,Lineage(graph.nodes)))
    return jobs


def prefix(left,right):
    result = dict(old=len(left),new=len(right),matched=min(len(left),len(right)))
    for i,(a,b) in enumerate(zip(left,right)):
        if version(a)!=version(b):
            result.update(matched=i, first_difference=sorted(k for k in a.keys()|b.keys()
                          if k not in a or k not in b or version(a[k])!=version(b[k])))
            break
    return result


def traces(job):
    calls,units,integrations = [],[],[]
    for event in job["events"]:
        row = event["details"]
        if event["event"]=="Inference":
            calls.append({k:v for k,v in row.items() if k!="elapsed_ns"})
        elif event["event"]=="Tool" and row["device"] in ("component/1","exercise/1"):
            target = units if row["device"]=="component/1" else integrations
            target.append({k:v for k,v in row.items() if k!="elapsed_ns"})
    # Independent QA closes each job at its own stopping point.
    return dict(requests=[{k:v for k,v in c.items() if k!="response"} for c in calls],
                calls=calls, components=units, integrations=integrations,
                products=[dict(text=r["text"]) for r in job["rows"]],
                versions=[{k:r[k] for k in ("candidate","parts","checks","decision")} for r in job["rows"]])


def reserve(job,calls,index,limits):
    """E96 relink and E97 roomier reserve one QA tool outside the next round."""
    row = job["rows"][index]
    count = row["calls"]
    ins,outs = (sum(c["response"][field] if c["state"]=="ok" else c.get(fallback,0)
                   for c in calls[:count]) for field,fallback in (("input","count"),("output","maximum")))
    left = dict(calls=limits["calls"]-count,tools=limits["tools"]-row["tools"]-1,
                tokens=limits["tokens"]-ins-outs,output=limits["output"]-outs)
    verdicts = job["cases"][index]["component"]
    parts = sum(v!="Pass" for v in verdicts.values()) or len(verdicts)
    n = parts*(2 if index+2 in (2,4) else 1)+1
    need = dict(calls=n,tools=parts+1,tokens=n*limits["context"],output=(n-1)*limits["per_call"]+32)
    return dict(round=index+2, available=left, required=need,
                insufficient=sorted(k for k in need if left[k]<need[k]))


def compare(old,new):
    require(old["order"]==new["order"] and old["model"]==new["model"],"changed order or equipment")
    a,b = traces(old),traces(new)
    result = dict(prefix={k:prefix(a[k],b[k]) for k in a},old_stop=old["stop"],new_stop=new["stop"],
                  first_extra_round=None)
    if old["stop"]=="reserve final inspection":
        result["old_refusal"] = reserve(old,a["calls"],len(old["rows"])-1,old["limits"])
        require(result["old_refusal"]["insufficient"],"unexplained reservation stop")
    # Evaluate old ceilings on the new run's own state, even after an earlier divergence.
    for i in range(len(new["rows"])-1):
        before = reserve(new,b["calls"],i,old["limits"])
        if before["insufficient"]:
            after = reserve(new,b["calls"],i,new["limits"])
            require(not after["insufficient"],"unfunded continuation")
            result["first_extra_round"] = dict(old=before,new=after,
                identical_through_prior_round=all(v["matched"]>=i+1 for k,v in result["prefix"].items()
                    if k in ("versions","products","integrations"))
                and result["prefix"]["calls"]["matched"]>=new["rows"][i]["calls"]
                and result["prefix"]["components"]["matched"]>=new["rows"][i]["tools"]-i-1)
            break
    return result


def study(base=Path("records")):
    old = load(base/"e96","relink")["replica"]
    arms = {m:load(base/"e97",m) for m in ("roomier","foothold")}
    orders = [{k:v["order"] for k,v in arm.items()} for arm in arms.values()]
    require(orders[0]==orders[1],"changed cohort")
    return dict(replica=compare(old,arms["roomier"]["replica"]),
                cases={m:{k:v["cases"] for k,v in arm.items()} for m,arm in arms.items()})


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
