"""Read only after closure. The diagnostic SQL result never enters a writer or a product."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, require
from cpe.studio import scope, tables
from study_count289 import inspect
from study_outcome import receipts


def verify():
    report = inspect("e290")
    order, book, calls = receipts(Path("records/e290"),"measures","q2")
    measurements = book["workspace"]["observations"]
    first = measurements["m1"]["data"]
    p = decode(first["hypothesis"].encode())
    require(p["criteria"]==decode(calls[2]["response"]["text"].encode()) and
            p["proposed"]==decode(calls[1]["response"]["text"].encode()), "lost binding")
    require(p["order"]==[[2,"DESC"],[3,"ASC"]] and
            first["program"].endswith(" ORDER BY 2 DESC, 3 ASC"),"different ranking")
    summary = report["runs"]["e290"]
    def columns(k):
        return [(r,int(a),int(b)) for r,a,b in report["runs"][k]["reported"]]
    before, now = columns("e289"), columns("e290")
    values = {(k,d["one"]+d["both"],d["total"]) for k,d in summary["groups"].items()}
    require(set(before)==set(now)==values and
            now==sorted(now,key=lambda r:(-r[1],r[2])), "observed order")
    # Contrast the two quantifiers using the frozen answer, without a new model response.
    original = dict(p["criteria"])
    require(original["match"]=="any","different operator")
    alternative = dict(original,match="every")
    spec = tables.catalog(order)["runs"]
    draft = scope.aggregate(calls[1]["response"]["text"],"runs",spec)
    _, sql = scope.classify("", "runs", spec, draft, lambda *args: encode(alternative).decode())
    require(sql!=first["program"] and sql.endswith(" ORDER BY 2 DESC, 3 ASC"),"diagnostic")
    test = tables.run(order,"sql",sql)
    require(test["status"]=="sensitive" and
            {tuple(r) for r in test["rows"]}=={(k,d["both"],d["total"])
                for k,d in summary["groups"].items()}, "not enough to restore the table")
    report["ranking"] = dict(applied=p["order"], proposal=original, same_row_set=True)
    report["assisted_table_only"] = dict(change="match", value="every", rows=test["rows"])
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(encode(verify()))
