"""Whole research cost. Different populations and controls must not be pooled as an effect."""
import json
from collections import Counter
from pathlib import Path

from study_freedom import summarize


def report():
    cohorts = {
        "e52":"development", "e53":"heldout", "e54x":"development",
        "e54":"heldout", "e55x":"development", "e55":"heldout",
    }
    runs = []
    costs = Counter()
    seen = set()
    for era, scope in cohorts.items():
        orders = summarize(Path("records", era))["orders"]
        for key, variants in orders.items():
            for mode, row in variants.items():
                entry = dict(cohort=era, scope=scope, task=key, mode=mode,
                             first=row["first"], final=row["current"],
                             dispatched=row["delivered"], terminal=row["terminal"])
                if scope == "heldout":
                    seen.add((era, key))
                for metric in ("input_tokens","output_tokens","calls","tools","wall_ns","cpu_ns","exam_ns"):
                    entry[metric] = row["resources"][metric]
                    costs[metric] += entry[metric]
                runs.append(entry)
    return dict(runs=len(runs), heldout_orders=len(seen),
                scheduled=Counter(row["scope"] for row in runs),
                delivered=Counter(row["scope"] for row in runs if row["dispatched"]),
                costs=costs, trials=runs)


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
