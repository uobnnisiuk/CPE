"""Post-seal E241. Match retry viewpoints to calls and the retained G3 history.

Run after studio_evidence check and study_movement153. The optional exam
directory repeats independent trajectories as counts only. Slot changes
compare retained products after all work through consecutive calls. View
request/reply matches use basealone at the same seed, when available.
"""
from collections import Counter
from pathlib import Path
import sys
from zipfile import ZipFile

from bench_playbook import schedule
from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.comparison import OPERATING
from cpe.studio.lineage import Lineage
from study_capacity176 import measure
from study_choices228 import rescore
from study_outcome import receipts
from study_production234 import contrast, profile, summary
from study_production236 import activity
from study_workshop import ordered

STYLES = ("baseunit","basealone","basereclaim","basereframe")


def changes(row, scores):
    trials,slots = row["trials"],row["slots"]
    for trial,score in zip(trials,scores["trials"],strict=True):
        # The independent movement in a proposal can disappear on rejection.
        trial["independent_movement"] = ({k:score[k] for k in ("gained","lost","kept")}
                                         if "gained" in score else None)
    for before,after in zip(slots,slots[1:]):
        public = independent = None
        if None not in (before["public"],after["public"]):
            a,b = (set(trials[s["selected"]-1]["public_ids"]) for s in (before,after))
            public = dict(gained=len(b-a),lost=len(a-b),kept=len(a&b))
        if None not in (before["independent"],after["independent"]):
            independent = after["independent"]-before["independent"]
        after.update(public_delta=public,independent_delta=independent)


def viewpoints(mode, book, row):
    activity(book,row)
    views = row["views"] = []
    if not book:
        return
    drafts,slots = book["attempts"],row["slots"]
    retries = [i for i,s in enumerate(slots,1) if s["node"]=="retry" and mode[:-1]=="basereframe"]
    completed = 0
    for node in ordered(Lineage(**book["trial_graph"])):
        if node["kind"]=="retention":
            completed += 1
        if node["kind"]!="viewpoint":
            continue
        plan = node["value"]
        i,active,sources = plan["slot"],plan["active"],plan["sources"]
        require(type(i) is int and len(views)<len(retries) and i==retries[len(views)] and i>1
                and plan["message"]==slots[i-1]["message"]
                and plan["action"] in ("independent","question","observed","local")
                and isinstance(plan["reason"],str),"unbound retry viewpoint")
        require(completed and completed==sum(len(s["proposals"]) for s in slots[:i-1])
                and active==drafts[completed-1]["selected"]==slots[i-2]["selected"]
                and isinstance(sources,list)
                and all(type(n) is int and 1<=n<=completed and drafts[n-1]["decision"] in node["parents"]
                        for n in [active,*sources]),"unbound viewpoint history")
        slot = slots[i-1]
        views.append(dict(plan,ref=version(node),after_trial=completed,seed=slot["seed"],
                          proposals=slot["proposals"],selected=slot["selected"]))
    require(len(views)==len(retries),"missing retry viewpoint")


def report(root, exam=None):
    campaign = decode(read(root/"campaign.json"))
    results = decode(read(root/"results.json"))
    movement = decode(read(root/"movement.json"))
    modes = campaign["modes"]
    require({s+b for s in STYLES for b in "ab"}==set(modes)==movement.keys()
            ==results["arms"].keys()==results["archives"].keys(),"arm coverage")
    orders = {f"q{i+1}":dict(arms={}) for i in range(len(results["arms"][modes[0]]))}
    require(orders and {k+".exam.json" for k in orders}==results["criteria"].keys(),"order coverage")
    sequence = schedule(modes,orders)
    if exam:
        from studio_evidence import snapshot
        bank = snapshot(exam,results["criteria"])
    common = {}
    for mode in modes:
        size,_,seed = OPERATING[mode]
        path = root/(mode+".zip")
        require(size=="base" and digest(read(path))==results["archives"][mode]
                and results["arms"][mode].keys()==orders.keys()==movement[mode].keys(),"archive coverage")
        with ZipFile(path) as archive:
            for key,job in orders.items():
                grade = results["arms"][mode][key]
                row,_,pin,kind,obj = measure(root,archive,campaign["cohort"],mode,key,grade)
                order,book,calls = receipts(root,mode,key)
                scores = movement[mode][key]
                require(kind=="library" and order.get("linkage")=="dag/1" and obj["seed"]==seed
                        and row["sequence"]==sequence[mode,key] and job.setdefault("input",pin)==pin
                        and job.setdefault("independent_cases",scores["cases"])==scores["cases"]
                        and common.setdefault("limits",obj["limits"])==obj["limits"]
                        and common.setdefault("model",obj["installation"])==obj["installation"],
                        "unmatched run")
                if exam:
                    cases = decode(bank[key+".exam.json"])
                    job["arms"][mode] = rescore(order,book["attempts"] if book else [],cases,scores)
                else:
                    job["public_cases"] = [dict(name=a["name"],count=len(a["tests"])) for a in order["api"]]
                    row.update(seed=seed,exam_ns=grade["exam_ns"])
                    row["resources"].update({k:grade["usage"][k] for k in ("inference_ns","test_ns")})
                    job["arms"][mode] = profile(order,book,calls,row,scores,obj["limits"])
                    changes(row,scores)
                    viewpoints(mode,book,row)
    if exam:
        return dict(orders=orders)
    for job in orders.values():
        arms = job["arms"]
        job["pairs"] = {style+b:{s+b:contrast(arms[s+b],arms[style+b]) for s in STYLES[:i]}
                        for i,style in enumerate(STYLES) if i>=2 for b in "ab"}
        for b in "ab":
            mode = "basereframe"+b
            matches = job["pairs"][mode]["basealone"+b]["by_seed"]
            for view in arms[mode]["views"]:
                match = matches[view["slot"]-1]
                require(view["seed"]==match["seed"],"unpaired viewpoint")
                view.update(same_request=match["same_request"],same_reply=match["same_reply"])
    totals = {s:summary(orders,s) for s in STYLES}
    for style,counts in totals.items():
        rows = [job["arms"][style+b] for job in orders.values() for b in "ab"]
        counts.update(views=Counter(v["action"] for r in rows for v in r["views"]),
                      opportunities=Counter(o["decision"] for r in rows for o in r["opportunities"]),
                      issued=Counter(p["route"] for r in rows for p in r["interventions"]),
                      installed=Counter(p["route"] for r in rows for p in r["interventions"] if p["adopted"]))
    return dict(**common,orders=orders,totals=totals)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(*map(Path,sys.argv[1:]))))
