"""Cross-era result accounting after verifying each archive at its own tag."""
from pathlib import Path
from collections import Counter
from zipfile import ZipFile
import sys

from cpe.plant import decode, encode, read, require, version
from study_freedom import summarize
from check_handoff import job


def record(era, mode):
    order, calls, material = job(era, mode, "pilot")
    fields = [dict(node=row["node"], seed=row["seed"], request=version(row["message"]),
                   answer=version(row.get("response",{}).get("text")), cap=row.get("maximum")) for row in calls]
    table = version(decode(material["current"].encode())["table.csv"]) if material else None
    verdict = summarize(Path("records", era))["orders"]["pilot"][mode]
    return dict(era=era, mode=mode, source=version(order), table=table, accepted=verdict["delivered"],
                use=verdict["used"], program_and_review=fields[:3] if mode=="field" else None)


def cohort(era):
    root = Path("records", era)
    results = decode(read(root/"results.json"))
    data = summarize(root)
    out = {}
    for mode, total in data["totals"].items():
        resources = total["resources"]
        with ZipFile(root/(mode+".zip")) as z:
            docs = [decode(z.read(key+"/runs/job/objective.json")) for key in data["orders"]]
        profile = {version([d["seed"],d["installation"],d["limits"]]) for d in docs}
        require(len(profile)==1,"ambiguous equipment")
        known = set()
        votes = Counter()
        for key, row in results["arms"][mode].items():
            for grade in row["grades"].values():
                case = key,grade["product"]
                if case not in known:
                    votes[tuple(grade["votes"])] += 1
                known.add(case)
        out[mode] = dict(equipment=profile.pop(), orders=total["n"],
                         delivered=total["delivered"], missing=total["missing_current"],
                         first_pass=total["first_pass"], current_pass=total["current_pass"],
                         reviewed=len(known), divided=sum(n for v,n in votes.items() if len(set(v))>1),
                         good_per_hour=round(total["delivered"]*3.6e12/resources["wall_ns"],3),
                         **{k:resources[k] for k in ("wall_ns","cpu_ns","input_tokens","output_tokens",
                                                    "tools","calls","repairs","intervention")})
    return out


def main():
    pilot = [record("e59","desk"),record("e59","query"),record("e60","field"),record("e61x","field")]
    a,b = pilot[-2:]
    require(len({item["source"] for item in pilot}) == 1 and
            all(read(Path("examples",era,"criteria.json")) == read(Path("examples/e59/criteria.json"))
                for era in ("e60","e61x")), "pilot drift")
    rounds = {era:cohort(era) for era in ("e59","e60","e61x","e61")}
    require(len({arm["equipment"] for phase in rounds.values() for arm in phase.values()}) == 1,
            "different objective budgets")
    work = summarize(Path("records/e61"))["orders"]
    contrasts = {}
    for left, right in (("desk","query"),("query","field"),("desk","field")):
        compare = {"rescued":[], "lost":[], "both":[], "neither":[]}
        for key, group in work.items():
            one, two = [group[m]["delivered"] for m in (left,right)]
            outcome = "both" if one and two else "lost" if one else "rescued" if two else "neither"
            compare[outcome].append(key)
        contrasts[left+"_to_"+right] = compare
    return dict(cold_runs=rounds, known=pilot,
                equal_first_three_calls=a["program_and_review"]==b["program_and_review"],
                equal_pilot_tables=len({p["table"] for p in pilot})==1,
                unseen=contrasts)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(main()))
