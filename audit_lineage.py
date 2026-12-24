"""After matching-tag verification. Attribute local changes separately from final acceptance."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import encode, decode, require, version
from cpe.studio import packet, tables, links, semantic
from cpe.studio.lineage import Lineage
from study_freedom import summarize


def material(archive, key, row):
    work = decode(archive.read(key+"/runs/job/g3.json"))["material"]
    order = decode(archive.read(key+"/input.json"))
    if not work:
        return dict(outcome="no candidate")
    ws = work["workspace"]
    trace = work.get("reasoning")
    if "attempts" in work:
        trial = Lineage(**work["trial_graph"])
        trial.check()
        require(trial.get(work["attempts"][-1]["decision"])["kind"]=="retain", "final selection")
        before, after = work["first"], work["current"]
        require(after == ws["shelf"][ws["versions"][-1]["name"]], "changed final")
        return dict(before=version(before), after=version(after), before_is_first=True,
                    changed=before!=after, outcome="retained trial "+str(work["attempts"][-1]["selected"]),
                    nodes=len(trial.nodes), links=sum(len(n["parents"]) for n in trial.nodes.values()),
                    prior_pass=row["first"], final=row["current"])
    after = work["current"]
    before = trace["before"] if trace else after
    require(after == ws["shelf"][ws["versions"][-1]["name"]], "changed final")
    result = dict(before=version(before), after=version(after),
                  before_is_first=before==work["first"],
                  changed=before!=after, outcome=trace["outcome"] if trace else "control",
                  prior_pass=row["first"] if before==work["first"] else None, final=row["current"])
    if order["kind"]=="investigation":
        for entry in ws["versions"]:
            file = ws["shelf"][entry["name"]]
            require(entry["digest"]==version(file), "version")
            link = ws["bindings"][entry["name"]]
            receipt = ws["observations"][link["measurement"]]
            note = tables.retrieve(order,receipt,link["ref"])
            prose = decode(file.encode())["report.txt"]
            require(packet.make(prose, note["columns"], note["rows"])==file and
                    link["report"]==version(prose), "broken table or report binding")
        result["same_csv"] = decode(before.encode())["table.csv"]==decode(after.encode())["table.csv"]
        require(result["same_csv"], "partial repair changed data")
    if not trace:
        return result
    g = Lineage(**trace["graph"])
    g.check()
    events = list(map(decode, archive.read(key+"/runs/job/events.jsonl").splitlines()))
    observations = [e["details"]["result"] for e in events if e["event"]=="Tool"]
    require(any(r["kind"]=="order" and r["value"]==version(order) for r in g.nodes.values()), "root")
    claims = [r for r in g.nodes.values() if r["kind"]=="interpretation"]
    result.update(nodes=len(g.nodes), links=sum(len(v["parents"]) for v in g.nodes.values()),
                  actions=[r["value"]["action"] for r in claims],
                  evidence=[], withdrawals=len(g.withdrawals))
    expired = {k for w in g.withdrawals for k in w["affected"]}
    if "priority" in trace:
        report = order["kind"]=="investigation"
        sheet = decode(before.encode())["table.csv"] if report else None
        body = decode(before.encode())["report.txt"] if report else before
        units = semantic.parts(order["kind"],body)
        refs = links.bindings(order,sheet)
        indexed = {}
        for ref,r in g.nodes.items():
            if r["kind"]!="claim":
                continue
            val = r["value"]
            item = val["review"]
            anchor = item["source"]
            unit = val["unit"]
            require(val["text"]==units[int(unit[1:])-1] and unit not in indexed, "stale claim")
            parent = g.nodes[r["parents"][-1]]
            require(parent["kind"]=="basis" and parent["value"]==dict(
                address=anchor,digest=version(refs[anchor])), "stale address")
            require((ref in expired)==result["changed"], "claim expiry")
            indexed[unit] = item
        require(set(indexed)=={"u"+str(i) for i,s in enumerate(units,1) if s.strip()}
                and trace["priority"]==links.choose(indexed), "coverage")
        result["claims"] = {k:[a["relation"],a["source"]] for k,a in indexed.items()}
        result["priority"] = trace["priority"]
        if result["changed"]:
            decision = g.nodes[trace["judgment"]]["value"]
            updated = decode(after.encode())["report.txt"] if report else after
            require(result["priority"]=="u"+decision["unit"] and
                    semantic.replace_part(order["kind"],body,decision)==updated, "out of scope")
    for ref,r in g.nodes.items():
        if r["kind"]=="observation":
            value = r["value"]
            require(value in observations, "unobserved")
            result["evidence"].append(dict(ref=ref, expired=ref in expired, scope=r["scope"]))
            if "hits" in value:
                for hit in value["hits"]:
                    text = order["files"][hit["file"]]
                    require(hit["source"]==version(text) and
                            text.startswith(hit["quote"],hit["offset"]), "lost source")
                result["search"] = dict(count=len(value["hits"]),engine=value["engine"])
            if "comparisons" in value:
                require(value["original"] == version(before), "wrong hypothesis")
                require(any(n["kind"] in ("alternative","reference") and version(n["value"])==value["alternative"]
                            for n in g.nodes.values()), "wrong alternative")
                if any(n["kind"]=="reference" for n in g.nodes.values()):
                    from cpe.studio import preserve
                    shown = preserve.witnesses(value)
                    for claim in claims:
                        advice = claim["value"]
                        if advice["action"]=="revise":
                            require(advice["difference"] in shown,"not a presented difference")
                    result["shown"] = len(shown)
                require(value["trials"]==len(value["comparisons"]), "trial count")
                first = next((x for x in value["comparisons"] if x["equal"] is False), None)
                require(value["witness"]==first, "unobserved witness")
                result["probe"] = {k:value[k] for k in
                                   ("executions","compared","probes","status","errors")}
                result["probe"]["disagreements"] = sum(
                    x["equal"] is False for x in value["comparisons"])
        if r["kind"]=="reference":
            require(r["value"]==order["files"]["module.py"], "wrong installed module")
        if r["kind"]=="attachment":
            name,h = r["value"]
            require(version(order["files"][name])==h, "source")
        if r["kind"]=="candidate" and r["value"]==result["before"] and result["changed"]:
            require(ref in expired, "old candidate still valid")
    if result["changed"]:
        require(g.get(trace["successor"])["value"]==result["after"] and
                trace["judgment"] in expired, "missing successor or unexpired advice")
    return result


def study(era):
    root = Path("records",era)
    stats = summarize(root)
    out = {}
    for arm in stats["totals"]:
        with ZipFile(root/(arm+".zip")) as z:
            for key,group in stats["orders"].items():
                out.setdefault(key,{})[arm] = material(z,key,group[arm])
    if len(stats["totals"])==2:
        experiment = list(stats["totals"])[-1]
        control, = set(stats["totals"])-{experiment}
        for key,variants in out.items():
            a,b = variants[control],variants[experiment]
            variants["matched_before"] = bool("after" in a and "before" in b and a["after"]==b["before"])
            if "after" in b and b["changed"] and b["prior_pass"] is None and variants["matched_before"]:
                b["prior_pass"] = a["final"]
    if era == "e64":
        with ZipFile("records/e63/split.zip") as z, ZipFile(root/"revisit.zip") as z2:
            def calls(archive):
                events = map(decode, archive.read("b/runs/job/events.jsonl").splitlines())
                return [version([e["details"][k] for k in ("message","seed","maximum")]+
                                [e["details"]["response"]["text"]])
                        for e in events if e["event"]=="Inference"]
            old = decode(z.read("b/runs/job/g3.json"))["material"]["current"]
            out["same_E63_output"] = version(old)==out["b"]["revisit"]["before"]
            out["same_E63_calls"] = calls(z)==calls(z2)[:len(calls(z))]
    return out


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(study(sys.argv[1])))
