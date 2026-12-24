"""After grading only. Recount E63 public sheets directly from the original attachments.

This is an independent case analysis, not a general verifier, producer or grade.
"""
import csv
from collections import Counter
from io import StringIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile


def recount(root):
    result = {}
    for mode in ("lens", "split"):
        with ZipFile(root/(mode+".zip")) as archive:
            def material(key):
                rows = json.loads(archive.read(key+"/runs/job/g3.json"))["material"]
                product = json.loads(rows["current"])
                return list(csv.reader(StringIO(product["table.csv"]))), product["report.txt"]
            def inputs(key):
                raw = archive.read(key+"/input.json")
                if raw != Path("examples/e63",key+".json").read_bytes():
                    raise ValueError("input mismatch")
                return json.loads(raw)["files"]

            docs = inputs("a")
            a, prose_a = material("a")
            expected = sorted([k, s.splitlines()[0].removeprefix("# ")] for k,s in docs.items())
            if a[0]!=["filename","title"] or sorted(a[1:])!=expected:
                raise ValueError("inventory mismatch")
            sold, missed = Counter(), Counter()
            for r in csv.DictReader(StringIO(inputs("b")["sales.csv"])):
                sold[r["kiosk"]] += int(r["sold"])
                missed[r["kiosk"]] += int(r["missed"])
            b, prose_b = material("b")
            totals = sorted([k, sold[k], missed[k], sold[k]+missed[k]] for k in sold)
            if (b[0]!=["kiosk","total_sold","total_missed","total_demand"] or
                    sorted([k,*map(int,n)] for k,*n in b[1:])!=totals):
                raise ValueError("aggregate mismatch")
            order = sorted(totals, key=lambda x:-x[3])
            cross = [dict(left=i[0], right=j[0], gap=i[3]-j[3]) for i,j in zip(order,order[1:])]
            result[mode] = dict(sources=len(expected), totals=totals,
                                prose_words=[len(v.split()) for v in [prose_a,prose_b]],
                                within_kiosk={r[0]:r[3]-r[1] for r in order}, between_kiosks=cross)
    return result


if __name__ == "__main__":
    json.dump(recount(Path("records/e63")), sys.stdout, sort_keys=True, indent=2)
    print()
