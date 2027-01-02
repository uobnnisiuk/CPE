"""After sealing, measure what was acquired by editing the recovery instead of the incumbent."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import branching, construct, salvage
from cpe.studio.lineage import Lineage
from study_location263 import fingerprint
from study_omit266 import recount,score
from study_preservation229 import replay
from study_workpiece272 import ROOT,cases,receipts


def use(order,old,first,new,second):
    common = next((i for i,(a,b) in enumerate(zip(first,second)) if fingerprint(a)!=fingerprint(b)),
                  min(len(first),len(second)))
    g = Lineage(**new["trial_graph"])
    g.check()
    before,after = old["attempts"],new["attempts"]
    signals = [r for r in g.nodes.values() if r["kind"]=="workpiece"]
    require(len(signals)<=1,"repeated change of source")
    result = dict(common=common,same=old["current"]==new["current"],
                  identical=len(first)==len(second)==common,source=None)
    if not signals:
        require(not any("material" in t for t in after),"unbound workpiece")
        return result
    event, = signals
    x = event["value"]
    a,w = after[:2]
    j = x["slot"]-1
    task = construct.recovered_task(order,a,[a,w])
    require(task and task[0]==x["target"] and task[2]==x["preserve"]
            and (x["active"],x["source"])==(1,2) and w["calls"]==j
            and {a["decision"],w["decision"],*(w["sources"][s] for s in task[2])}
                <=set(event["parents"]),"source not available")
    slot = second[j]
    require(slot["node"]=="retry" and slot["maximum"]==1600 and
            slot["message"].get("start")=="def "+task[0]+"(xs):\n","not local")
    matched = (common==j and len(first)>j and len(before)>1 and
               first[j]["node"]=="retry" and not first[j]["message"].get("start")
               and all(slot[f]==first[j][f] for f in ("seed","device","maximum"))
               and before[:2]==after[:2])
    target = dict(x,matched=matched,seed=slot["seed"],public=w["trace"]["passed"],
                  active_public=a["trace"]["passed"],held_workpiece=w["selected"]==2,
                  linked=None)
    result["source"] = target
    edits = [t for t in after if "material" in t]
    if not edits:
        return result
    edit, = edits
    require(edit["base"]==1 and edit["material"]==2 and edit["number"]==3 and
            edit["plan"]==dict(route="isolateunit",target=task[0]),"wrong origin")
    accepted = edit["selected"]==3
    keep = [s for s in task[2] if w["sources"][s]==edit["sources"].get(s)
            and w["units"][s]==edit["units"].get(s)]
    final = after[after[-1]["selected"]-1]
    require(not accepted or (salvage.observed(edit) and edit["screen"]["verdict"]=="Pass"
            and keep==task[2]),"partial acceptance")
    target["linked"] = dict(accepted=accepted,kept=keep,
        observed=salvage.observed(edit),public=edit["trace"]["passed"],
        added=sorted(set(edit["trace"]["passed"])-set(w["trace"]["passed"])),
        lost=sorted(set(w["trace"]["passed"])-set(edit["trace"]["passed"])),
        remained=[s for s in keep if w["sources"][s]==final["sources"].get(s)])
    return result


def known(private=None):
    jobs = decode(read(ROOT/"live.json"))
    diagnostic = decode(read(Path("records/e271/reuse.json")))
    output = {}
    for label,raw,mode,changed in cases():
        n,k,m = label.split("-")
        root = Path("records/e"+n)
        o,old,first = receipts(root,m,k)
        require(changed==(label in jobs),"scope drift")
        calls = jobs[label]["calls"] if changed else first
        new,cost = replay(raw,mode,calls)
        require(not cost["omitted"],"not the realized course")
        report = use(o,old,first,new,calls)
        if not changed:
            require(report["identical"] and report["same"] and not report["source"]
                    and recount(old)==recount(new),"changed replay")
        else:
            require(jobs[label]["material"]==version(new) and jobs[label]["mode"]==mode,
                    "different operating history")
            row = diagnostic[label]["trial"]
            prior, = [e["details"] for e in row["events"] if e["event"]=="Inference"]
            item = report["source"]
            require(item and item["matched"],"incomparable intervention")
            call = calls[item["slot"]-1]
            report["same_diagnostic"] = (all(prior[t]==call[t] for t in
                ("device","message","maximum","seed","response")) and row["product"]==new["current"])
        report.update(usage=cost["costs"],final=recount(new)["product"],mode=mode)
        if private:
            from studio_evidence import snapshot
            bank = snapshot(private/root.name/"exam",decode(read(root/"results.json"))["criteria"])
            tests = decode(bank[k+".exam.json"])
            report = dict(control=score(o,old,tests),trial=score(o,new,tests))
        output[label] = report
    require(set(jobs)==set(diagnostic) and len(output)==36,"wrong sample")
    return output


if __name__=="__main__":
    sys.stdout.buffer.write(encode(known(Path(sys.argv[1]) if sys.argv[1:] else None)))
