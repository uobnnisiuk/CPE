"""Cross-cohort study, only after separate tag-specific replays. No hidden inputs."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from study_prefix import load, prefix, traces


def summarize(root):
    costs = {k:0 for k in ("calls","input_tokens","output_tokens","tools","intervention",
                           "wall_ns","cpu_ns","exam_ns")}
    visits = {}
    cohorts = {}
    for epoch,held in ((97,{"fresh"}),(98,{"design","theory"}),(99,{"cross"})):
        base = root/("e"+str(epoch))
        trials = decode(read(base/"curve.json"))
        library = epoch!=98
        if library:
            trials = trials["arms"]
            units = decode(read(base/"units.json"))
        rows = decode(read(base/"comparison.json"))["orders"]
        manifest = decode(read(base/"campaign.json"))
        a,b = manifest["modes"]
        require(set(trials)=={a,b} and held<=set(rows),"arms or population")
        result = {}
        for task,arms in rows.items():
            require(arms[a]["limits"]==arms[b]["limits"],"different budgets")
            digests = set()
            outputs = {}
            for mode in (a,b):
                run = arms[mode]
                for k in costs:
                    costs[k] += run["resources"][k]
                series = trials[mode]["tasks"][task]
                digests.add(series["initial" if library else "opening"])
                timeline = series["trials"]
                require(series["delivered"]==run["delivered"],"disposition")
                touched = [i+1 for i,x in enumerate(timeline)
                           if x["selected_pass" if library else "candidate_pass"]]
                detail = dict(successful_drafts=touched,
                              first_selected_pass=next((i+1 for i,x in enumerate(timeline)
                                                        if x["selected_pass"]),None),
                              delivered=run["delivered"],integrations=len(timeline))
                if library and timeline:
                    checks = units[mode][task]
                    active = [{k for k,v in r["outcomes"].items() if v=="Pass"} for r in checks]
                    detail.update(passing_units=[len(x) for x in active],
                                  prior_passes_lost=[sorted(x-y) for x,y in zip(active,active[1:])])
                    require(len(checks)==len(timeline) and all(r["full_pass"]==x["selected_pass"]
                            for r,x in zip(checks,timeline)),"unit accounting")
                outputs[mode] = detail
                if task=="replica" and mode=="roomier":
                    visits[epoch] = traces(load(base,mode)[task])
            result[task] = dict(held_out=task in held,matched=None not in digests and len(digests)==1,
                                arms=outputs,added=arms[b]["delivered"] and not arms[a]["delivered"],
                                lost=arms[a]["delivered"] and not arms[b]["delivered"])
        cohorts["e"+str(epoch)] = result
    before,after = visits[97],visits[99]
    stable = {k:prefix(v,after[k]) for k,v in before.items()}
    return dict(costs_including_repeated_orders=costs,cohorts=cohorts,replicated_control=stable)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(summarize(Path("records"))))
