"""After both seals. Check source → tool measurement → issued table independently of votes."""
from pathlib import Path
from zipfile import ZipFile
import sys

from challenge_workspace import exercise_workspace
from cpe.plant import Halt, decode, encode, read, require, version
from cpe.studio import packet, tables
from study_outcome import receipts
from study_feedback282 import observations, present


def summarize(root, mode, key, row, setup):
    order, book, calls = receipts(root, mode, key)
    with ZipFile(root/(mode+".zip")) as z:
        obj = decode(z.read(key+"/runs/job/objective.json"))
    limits = {k:obj[k] for k in ("seed","limits","installation")}
    require(limits == setup.setdefault("conditions", limits), "equipment changed")
    info = dict(usage=row["usage"], elapsed_ns=row["elapsed_ns"], cpu_ns=row["cpu_ns"],
                exam_ns=row["exam_ns"], delivered=bool(row["file"]),
                activities=[[c["node"], c["seed"], c["maximum"]] for c in calls])
    if book:
        ws = book["workspace"]
        final = ws["versions"][-1]["name"]
        binding = ws["bindings"][final]
        observation = ws["observations"][binding["measurement"]]
        measured = tables.retrieve(order, observation, binding["ref"])
        draft = decode(book["current"].encode())
        # Writer postprocessing can normalize the trailing newline.
        require(book["current"] == ws["shelf"][final] and
                packet.make(draft["report.txt"], measured["columns"], measured["rows"]) ==
                book["current"], "table drift")
        info.update(rows=len(measured["rows"]), method=observation["data"]["method"],
                    measurement=binding["ref"], table=version(draft["table.csv"]),
                    allocations=[x["observation"] for x in ws["history"] if x["operation"]=="allocate"])
    return info


def check_population():
    rows = list(observations())
    head, route = rows[0][:2]
    without_route = [r for r in rows if r[:2] != (head, route)]
    without_order = [r for r in rows if r[0] != head]
    for case in (rows[:-1], rows+rows[:1], without_route, without_order):
        try:
            present(case, "check", True)
        except Halt as e:
            if str(e) != "incomplete or duplicate":
                raise
        else:
            raise ValueError("bad pair accepted")


def study():
    check_population()
    out = {}
    for mode, sub in (("prior",""), ("split","allocated")):
        src, root = Path("examples/e282")/sub, Path("records/e282")/sub
        for filename in ("q1.json","q2.json","criteria.json"):
            require(read(src/filename)==read(Path("examples/e282")/filename), "contract drift")
        result = decode(read(root/"results.json"))
        require(list(result["arms"])==[mode], "different production")
        out[mode] = {k:summarize(root, mode, k, v, out) for k,v in result["arms"][mode].items()}
        out[mode]["checks"] = exercise_workspace(src, root)
    return out


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(study()))
