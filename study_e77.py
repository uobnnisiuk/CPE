"""Offline, after studio_evidence check. Per-trial decisions cannot use these scores."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, require, version
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from studio_evidence import candidates
from study_freedom import summarize


def check_offsets(offsets, entries, calls, tools, duration, *, restore=False):
    require(len(entries) == len(offsets), "missing timestamp")
    prev, a, b = 0, 0, 0
    for row, clock in zip(entries, offsets):
        m, n = row["calls"], row["tools"]
        actions = row.get("development",{}).get("finding",{}).get("steps",[])
        zero = restore and actions and all(s.get("method")=="restore" for s in actions)
        require(a <= m <= len(calls) and (a < m or zero) and b < n <= len(tools), "nonmonotone usage")
        spent = sum(c["elapsed_ns"] for c in calls[a:m]+tools[b:n])
        require(type(clock) is int and prev < clock <= duration and clock-prev >= spent, "trial timestamp")
        prev, a, b = clock, m, n
    require(duration-prev >= sum(c["elapsed_ns"] for c in calls[a:]+tools[b:]), "end timestamp")


def measure(z, key, mode, status, grades, seen):
    ticket = decode(z.read(key+".json"))
    job = key+"/runs/job/"
    order = decode(z.read(key+"/input.json"))
    data = decode(z.read(job+"g3.json"))["material"]
    events = list(map(decode, z.read(job+"events.jsonl").splitlines()))
    calls = [e["details"] for e in events if e["event"]=="Inference"]
    tools = [e["details"] for e in events if e["event"]=="Tool"]
    times = ticket.get("trial_ns", [])
    result = dict(delivered=status["delivered"], first=status["first"], final=status["current"],
                  terminal=status["terminal"], full_cost=status["resources"], trials=[])
    for grade in grades.values():
        require(seen.setdefault((key, grade["product"]), grade)==grade, "divergent grading")
    if not data:
        require(not status["delivered"] and status["status"]=="Blocked", "missing material")
        result["unsealed_steps"] = len(times)
        return result
    book = data["attempts"]
    check_offsets(times, book, calls, tools, ticket["production_ns"])
    require(candidates(data).keys()==grades.keys(), "grade coverage")
    g = Lineage(**data["trial_graph"])
    g.check()
    previous, success = 0, False
    for i, (item, end) in enumerate(zip(book, times), 1):
        m = item["calls"]
        stage = [c for c in calls[previous:m] if c["state"]=="ok"]
        previous = m
        draft, = [c for c in stage if c["node"] in ("draft", "produce")]
        candidate = g.get(item["candidate"])
        require(candidate["kind"]=="candidate" and candidate["value"]==dict(
            number=i, prompt=version(draft["message"]), text=version(item["text"]))
            and content(draft["response"]["text"],order)==item["text"], "wrong edition")
        ref = g.get(item["decision"])
        screen = g.get(ref["parents"][0])
        require(ref["kind"]=="retain" and ref["value"]==dict(selected=item["selected"],reason=item["reason"])
                and screen["parents"]==[item["candidate"]] and screen["value"]==item["screen"]
                and ref["parents"][1:]==([book[i-2]["decision"]] if i>1 else []), "unbound choice")
        passed = grades["trial"+str(i)]["passed"]
        success |= passed
        responses = [c["response"] for c in calls[:m] if c["state"]=="ok"]
        ins, outs = (sum(r[k] for r in responses) for k in ("input","output"))
        for c in calls[:m]:
            if c["state"]=="fault":
                ins += c.get("count",0)
                outs += c.get("maximum",0)
        point = dict(candidate_pass=passed, any_pass=success, selected=item["selected"],
                     selected_pass=grades["trial"+str(item["selected"])]["passed"],
                     reason=item["reason"], repeated=item["repeat"], public=item["screen"]["verdict"],
                     calls=m, tools=item["tools"], input=ins, output=outs, tokens=ins+outs,
                     decision_ns=end, triggers=[c["node"] for c in stage])
        parent, = candidate["parents"]
        if i==1:
            require(g.get(parent)["value"]==version(order), "wrong order")
        else:
            plan, = [c for c in stage if c["node"] in ("experiment","design")]
            note = g.get(parent)
            memo, design = note["value"]["prior"], note["value"]["record"]
            previous_draft = book[book[i-2]["selected"]-1]["text"]
            require(note["kind"]=="investigation" and bool(memo)==(mode in ("accumulate","isolate"))
                    and bool(memo)==item["memory_used"] and memo in plan["message"]["text"]
                    and note["value"]["note"]==item["lesson"] and item["lesson"] in draft["message"]["text"]
                    and (book[i-2]["decision"] in note["parents"])==bool(memo), "context mismatch")
            point.update(method=design["method"], strategy=design.get("proposal",{}).get("approach"),
                         source_matches=design.get("matching"), measurement=design.get("observation",{}).get("status"),
                         prior_to_plan=bool(memo and previous_draft in memo),
                         prior_to_draft=bool(memo and memo in draft["message"]["text"] and previous_draft in memo))
        result["trials"].append(point)
    require(result["trials"][-1]["selected_pass"]==status["current"]
            and result["trials"][0]["candidate_pass"]==status["first"], "version score")
    return result


def curve(rows, field, cap):
    # Ended jobs keep their last state. Missing decisions never become successes.
    active = []
    for row in rows:
        steps = row["trials"]
        allowed = steps[:cap] if field=="round" else [s for s in steps if s[field]<=cap]
        if allowed:
            active.append(allowed[-1])
    return dict(cap=cap, orders=len(rows), observed=len(active),
                any_pass=sum(r["any_pass"] for r in active),
                selected_pass=sum(r["selected_pass"] for r in active),
                totals={k:sum(r[k] for r in active) for k in
                        ("calls","tools","input","output","tokens","decision_ns")})


def study(root):
    summary = summarize(root)
    grades = decode((root/"results.json").read_bytes())["arms"]
    modes, seen = {}, {}
    for mode in ("resample","accumulate"):
        with ZipFile(root/(mode+".zip")) as z:
            tasks = {key:measure(z,key,mode,arms[mode],grades[mode][key]["grades"],seen)
                     for key,arms in summary["orders"].items()}
        rows = list(tasks.values())
        modes[mode] = dict(tasks=tasks,
                           by_round=[curve(rows,"round",k) for k in (1,2,3)],
                           by_tokens=[curve(rows,"tokens",k) for k in (1000,2500,5000,10000,36000)],
                           by_time=[curve(rows,"decision_ns",k*10**9) for k in (30,60,120,240,1200)],
                           totals=summary["totals"][mode])
    pairs = {}
    for key, common in summary["pairs"]["resample_vs_accumulate"].items():
        a,b = [m["tasks"][key] for m in modes.values()]
        pairs[key] = dict(prefix=common, matched=common["response_prefix"]>0 and a["first"]==b["first"],
                          gain=b["delivered"] and not a["delivered"],
                          loss=a["delivered"] and not b["delivered"])
    return dict(arms=modes, pairs=pairs)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path("records/e77"))))
