"""E88–91 descriptive accounting after per-tag verification. Never pool the arms as one trial."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, require


PAIRS = {"e88": ("spacious","frontier"), "e89": ("frontier","amend"),
         "e90": ("spacious","outline"), "e91": ("outline","relate")}
COSTS = ("wall_ns","cpu_ns","calls","tools","input_tokens","output_tokens","intervention")


def report(*, include_e91=False):
    total = dict.fromkeys(COSTS,0)
    runs, paired = {}, {}
    cohorts = ["e88","e88x","e89","e89x","e90"]
    if include_e91:
        cohorts.append("e91")
    for era in cohorts:
        base = Path("records",era)
        grades = decode((base/"results.json").read_bytes())["arms"]
        curves = decode((base/"curve.json").read_bytes())
        require(grades.keys()==curves.keys(),"missing arm")
        cohort = runs[era] = {}
        for mode, arm in curves.items():
            with ZipFile(base/(mode+".zip")) as archive:
                require(grades[mode].keys()==arm["tasks"].keys(),"missing order")
                for key, row in arm["tasks"].items():
                    for field in COSTS:
                        total[field] += row["full_cost"][field]
                    scores = grades[mode][key]["grades"]
                    qa = decode(archive.read(key+"/runs/job/evidence.json"))
                    selected = row["trials"][-1]["selected"]
                    current = scores["current"]
                    require(current==scores["trial"+str(selected)] and
                            current["product"]==qa["product"],"unbound assessment")
                    passed = [i for i,t in enumerate(row["trials"],1) if t["candidate_pass"]]
                    require(all(scores["trial"+str(i)]["passed"]==t["candidate_pass"]
                                for i,t in enumerate(row["trials"],1)),"draft outcome")
                    require(not row["delivered"] or (qa["result"]["verdict"]=="Pass"
                            and current["passed"]), "unqualified dispatch")
                    cohort.setdefault(key,{})[mode] = dict(
                        order=digest(archive.read(key+"/input.json")), opening=row["opening"],
                        initial_pass=row["first"],passing_drafts=passed,selected=selected,
                        public=row["trials"][-1]["public"],runtime_gate=qa["result"]["verdict"],
                        examiner_gate=current["technical"]["verdict"],votes=current["votes"],
                        selected_pass=current["passed"],delivered=row["delivered"])
        if era in PAIRS:
            paired[era] = {}
            for key,arms in cohort.items():
                a,b = (arms[m] for m in PAIRS[era])
                require(a["order"]==b["order"] and a["opening"] and a["opening"]==b["opening"]
                        and a["initial_pass"]==b["initial_pass"],"different opening")
                paired[era][key] = dict(arms=PAIRS[era],first=a["initial_pass"],
                    control=a["delivered"],proposal=b["delivered"],
                    added=not a["initial_pass"] and not a["delivered"] and b["delivered"],
                    lost=a["delivered"] and not b["delivered"])
    return dict(new_pairs=paired,all_runs=runs,total_resources=total)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
