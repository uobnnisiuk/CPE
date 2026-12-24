"""E56 retrospective stress tests, offline after grading only."""
from pathlib import Path
import json

import verify_receipt_product as extra
from cpe.plant import decode, read, require
from study_freedom import summarize


def report():
    root = Path("records/e56")
    extra.MODES = ("transfer",)
    test = extra.report(root)
    matched = {}
    for key, era in (("upgrade","e54"), ("infer","e53")):
        old, new = (Path("examples")/name for name in (era,"e56"))
        require(read(old/(key+".json")) == read(new/(key+".json")), "pilot input")
        prior, now = (decode(read(folder/"criteria.json")) for folder in (old,new))
        require(any(name.startswith(key+".exam.") and prior[name] == now[name] for name in now),
                "pilot criteria")
        rows = {**summarize(Path("records")/era)["orders"][key],
                **summarize(root)["orders"][key]}
        require(all(row["limits"] == rows["wide"]["limits"] for row in rows.values()), "ceiling")
        matched[key] = {name:dict(first=row["first"], delivered=row["delivered"], calls=row["used"]["calls"],
                                  elapsed_ns=row["resources"]["wall_ns"], tokens=row["used"]["tokens"])
                        for name,row in rows.items()}
    return dict(known=matched, robustness=test)


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
