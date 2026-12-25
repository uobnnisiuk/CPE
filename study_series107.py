"""Count the first paired encounter only once. Includes failed and unshipped runs.

Each archive is replayed at its own tag by verify_e113_series.sh.
This report uses their receipts, never their assessments for production.
"""
from collections import Counter
from pathlib import Path
import sys

from cpe.plant import decode, read, encode, digest, require


def report():
    seen, costs, fresh, all_runs = {}, Counter(), Counter(), Counter()
    for era in range(107,114):
        source = Path("examples")/f"e{era}"
        pin = decode(read(source/"manifest.json"))
        root = Path("records")/f"e{era}"
        grades = decode(read(root/"results.json"))
        inputs = decode(read(root/"workshop.json"))
        for attachment in pin["orders"]:
            key, sha = attachment["key"],attachment["sha256"]
            require(sha==digest(read(source/(key+".json"))),"wrong order")
            pair = inputs["orders"][key]
            runs = pair["arms"]
            require(set(pin["modes"])==runs.keys(),"missing arm")
            new = sha not in seen
            if new:
                require(pair["same_first"] and len(runs)==2 and pin["modes"][0]=="openlab",
                        "unmatched first encounter")
                a, b = (runs[m] for m in pin["modes"])
                fresh.update(orders=1, first=int(a["initial"] is True),
                             free=int(a["shipped"]), proposed=int(b["shipped"]),
                             combined=int(a["shipped"] or b["shipped"]),
                             both=int(a["shipped"] and b["shipped"]),
                             free_only=int(a["shipped"] and not b["shipped"]),
                             proposed_only=int(b["shipped"] and not a["shipped"]))
                seen[sha] = dict(key=key,first_era=era,orders=[])
            for mode,row in runs.items():
                g = grades["arms"][mode][key]
                s = g["usage"]
                closed = bool(g["file"])
                require(row["shipped"]==closed and (not closed or g["grades"]["current"]["passed"]),
                        "release mismatch")
                costs.update({k:s[k] for k in ("calls","tools","input_tokens","output_tokens",
                                              "intervention","inference_ns","test_ns")})
                costs.update(elapsed_ns=g["elapsed_ns"],exam_ns=g["exam_ns"])
                all_runs.update(runs=1, delivered=int(closed),
                                available=int(bool(row["qualified"])),
                                missed=int(not closed and bool(row["qualified"])))
                seen[sha]["orders"].append(dict(era=era,mode=mode,delivered=closed,
                     first_pair=new,qualified=row["qualified"],calls=s["calls"],
                     input=s["input_tokens"],output=s["output_tokens"],elapsed_ns=g["elapsed_ns"]))
    diag = decode(read(Path("records/e111/diagnostic.json")))
    separate = Counter()
    for case in diag.values():
        for item in case.values():
            separate.update(calls=1,input=item["input"],output=item["output"],wall_ns=item["wall_ns"])
    return dict(orders=seen,first_encounter=fresh,production_runs=all_runs,
                production_cost=costs,additional_diagnostic=separate)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
