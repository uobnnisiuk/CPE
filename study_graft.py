"""Post-hoc paired prefix and uptake check. No grade is used by production."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import read, decode, encode, require
from study_relay import cohort


def report():
    root = Path("records/e112")
    old, original = cohort("e109", ("openlab","relay"))
    new, current = cohort("e112", ("graft",))
    table = {}
    with ZipFile(root/"graft.zip") as z:
        for key, trial in new["graft"].items():
            base = old["relay"][key]
            comparison = {k:trial[k]==base[k] for k in
                          ("objective","order","initial_call","initial_product",
                           "side_events","side_responses","side_tools","transfer","side")}
            timing = ("control_in_calls","packet_in_calls")
            def payload(row):
                return {k:v for k,v in (row["transfer"] or {}).items() if k not in timing}
            comparison["same_return_content"] = payload(base)==payload(trial)
            pin = key+".exam.json"
            comparison["exam"] = current[pin]==original[pin]
            comparison["branch_products"] = ([b["product"] for b in trial["branches"]]==
                                             [b["product"] for b in base["branches"]])
            m = decode(z.read(key+"/runs/job/g3.json"))["material"]
            attempts = m["attempts"] if m else []
            checks = []
            for item in attempts:
                if item["plan"]["route"]!="graft":
                    continue
                parent = m["trial_graph"]["nodes"][item["candidate"]]["parents"]
                donor, = [d for d in attempts[:item["number"]-1]
                          if d["candidate"] in parent and d["plan"]["route"]=="side"]
                require(item["screen"]==donor["screen"] and item["text"]==donor["text"]
                        and donor["added"] and not donor["lost"], "reintegration mismatch")
                checks.append(dict(original=donor["number"], rechecked=item["number"],
                                   kept=item["selected"]==item["number"], gain=donor["added"]))
            table[key] = dict(comparison=comparison,
                    matched=bool(trial["side_complete"] and trial["transfer"] and all(comparison.values())),
                    matched_through_branch=bool(trial["side_complete"] and trial["transfer"]
                         and all(v for k,v in comparison.items() if k!="transfer")),
                    notification_positions=[{k:(row["transfer"] or {}).get(k) for k in timing}
                                            for row in (base,trial)],
                    reintegrations=checks, previous_delivery=base["shipped"],
                    submitted=trial["selected"], delivered=trial["shipped"],
                    qualified=trial["qualified"], actions=trial["actions"])
    return table


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
