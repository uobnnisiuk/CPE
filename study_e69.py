"""Cost and delivery reconciliation, separate known orders and comparisons."""
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
import sys

from cpe.plant import require, read, decode, encode, version
from study_freedom import summarize


PAIRS = {"e65":("wide","bridge"), "e66":("prior","bridge"), "e67x":("bridge","redirect"),
         "e68x":("prior","stress"), "e69x":("redirect","mirror")}


def postflight(era, arm, key, archive, checks):
    """Identify failed tool requests and reconcile every triggered contrast in the sealed runs."""
    order = decode(archive.read(key+"/input.json"))
    base = key+"/runs/job/"
    work = decode(archive.read(base+"g3.json"))["material"]
    if not work:
        return
    ws = work["workspace"]
    label = "/".join((era,arm,key))
    if order["kind"]=="maintenance":
        activity = []
        for step in ws["history"]:
            if step["operation"]=="draft":
                break
            obs = step["observation"]
            activity.append(dict(operation=step["operation"],status=obs.get("status")
                                 if isinstance(obs,dict) else None))
        checks["before_first_draft"][label] = activity
    if arm!="stress":
        return
    events = map(decode,archive.read(base+"events.jsonl").splitlines())
    tools = [e["details"]["result"] for e in events if e["event"]=="Tool"
             and e["details"]["device"]=="perturb/1"]
    closed = {r["parent"] for r in tools if r["status"]=="unchanged"}
    live = {r["parent"] for r in tools if r["status"]=="changed"}
    referenced = {v["ref"] for v in ws["bindings"].values()}
    require(closed=={w["parent"] for w in ws.get("withdrawn",{}).values()}, "incomplete withdrawals")
    require(referenced and referenced<=live and not referenced & closed, "unprobed evidence")
    checks["stress"][label] = dict(withdrawn=sorted(closed),reacted=sorted(live),used=sorted(referenced))


def study():
    checks = dict(before_first_draft={},stress={})
    known = {"e64","e67","e68","e69"}
    return reconcile(("e64","e65","e66","e67","e67x","e68","e68x","e69","e69x"),
                     known,PAIRS,postflight,checks)


def reconcile(phases, known, pairs, inspect, checks):
    costs, fresh, methods = Counter(), {}, {}
    split = {k:Counter() for k in ("control","experiment","known")}
    equipment, blinded = set(), set()
    for era in phases:
        root = Path("records",era)
        summary = summarize(root)
        require(summary==decode(read(root/"comparison.json")), "inconsistent summaries")
        report = decode(read(root/"results.json"))
        if era in known:
            (name,) = summary["totals"]
            roles = {name:"known"}
        else:
            control, trial = pairs[era]
            roles = {control:"control", trial:"experiment"}
        require(roles.keys()==summary["totals"].keys(),"unexpected comparison")
        for arm, total in summary["totals"].items():
            r = total["resources"]
            segment = split[roles[arm]]
            segment.update(r)
            segment.update(dict(orders=total["n"], first=total["first_pass"], last=total["current_pass"],
                                no_first=total["missing_first"], no_last=total["missing_current"],
                                delivered=total["delivered"]))
            costs.update(r)
            costs.update(dict(jobs=total["n"],dispatches=total["delivered"]))
            methods[era+"/"+arm] = dict(total=total["n"], sent=total["delivered"],
                                        calls=r["calls"],tools=r["tools"],wall_ns=r["wall_ns"],
                                        input=r["input_tokens"],output=r["output_tokens"])
            with ZipFile(root/(arm+".zip")) as z:
                for key,row in summary["orders"].items():
                    segment["failed_first_to_delivery"] += int(row[arm]["first"] is False and row[arm]["delivered"])
                    segment["lost_first"] += int(row[arm]["first"] is True and not row[arm]["delivered"])
                    inspect(era,arm,key,z,checks)
                    goal = decode(z.read(key+"/runs/job/objective.json"))
                    equipment.add(version([goal["installation"],goal["limits"]]))
                    require(all(value<=goal["limits"][k] for k,value in row[arm]["used"].items()),
                            "limit exceeded")
                    for item in report["arms"][arm][key]["grades"].values():
                        if item["votes"]:
                            blinded.add((era,key,item["product"]))
            if era not in known:
                for key,row in summary["orders"].items():
                    fresh.setdefault(era+"/"+key,{})[arm]=row[arm]["delivered"]
    require(len(equipment)==1,"changed comparison equipment")
    # Each order counts once in the paired outcome, even if both variants deliver.
    wins = Counter()
    for key,arms in fresh.items():
        require(len(arms)==2,"unpaired order")
        control, experiment = pairs[key.split("/")[0]]
        ok,trial = arms[control],arms[experiment]
        wins["both" if ok and trial else "regressed" if ok else "rescued" if trial else "neither"]+=1
    require(sum(split.values(),Counter())["orders"]==costs["jobs"],"trial count")
    require(split["control"]["orders"]==split["experiment"]["orders"]==len(fresh), "unequal groups")
    return dict(postflight=checks,strata=split,equipment=equipment.pop(), including_known=dict(costs), arms=methods,
                paired_control_first=[dict(order=k, control=pairs[k.split("/")[0]][0],
                                           experiment=pairs[k.split("/")[0]][1],
                                           delivered=arms) for k,arms in fresh.items()],
                descriptive_only=dict(wins), anonymous_votes=2*len(blinded))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
