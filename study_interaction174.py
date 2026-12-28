"""Post-seal only. Compare sampled state and returns of the four E172 masks."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import lab_worker
from cpe.studio.interventions import omissions
import study_mask172
from study_outcome import receipts


ENTRY = "pass_rates"


def products():
    root = Path("records/e170")
    pin = decode(read(root/"results.json"))["archives"]["renewlong"]
    require(digest(read(root/"renewlong.zip")) == pin, "archive drift")
    order, book, _ = receipts(root, "renewlong", "u1")
    donor, draft = (book["attempts"][i-1] for i in (4, 13))
    omitted, = (text for edit, text in omissions(order, draft)
                if edit["unit"] == ENTRY and edit["line"] == 10)
    old = "int(pass_percentage // 100 * 100)"
    new = "int(percentage // 1)"
    require(new in donor["units"][ENTRY] and draft["text"].count(old) == 1, "binding drift")

    masks = study_mask172.study()
    require(masks == decode(read(Path("records/e172/mask.json")))["old"], "E172 replay drift")
    texts, versions = {}, {}
    for row in masks:
        omit, convert = row["omit"], row["convert"]
        label = ("both" if convert else "omit") if omit else ("convert" if convert else "base")
        text = omitted if omit else draft["text"]
        if convert:
            text = text.replace(old, new.replace("percentage", "pass_percentage"))
        require(digest(text.encode()) == row["product"], "unbound intervention")
        texts[label] = text
        versions[label] = dict(omit=omit, convert=convert, product=row["product"],
                               public=row["public"], matching_positions=len(row["matches"]))
    require(len(texts) == len(set(texts.values())) == 4, "missing intervention")
    tests, = (api["tests"] for api in order["api"] if api["name"] == ENTRY)
    return tests, texts, versions


def observe(text, xs):
    answer = lab_worker.run({"product.py": text}, ENTRY, xs, trace=True)
    value = answer.get("value")
    require(answer["ok"] and type(value) is list and len(value) == 1
            and type(value[0]) is int, "unobserved return")
    rows = answer.get("trace", [])
    # The worker samples changes only. Missing updates do not establish equality.
    changes = [[r["after"], r["locals"]["passes"]] for r in rows if "passes" in r["locals"]]
    samples = [r["locals"]["pass_percentage"] for r in rows if "pass_percentage" in r["locals"]]
    bypass = any(r["after"] == 15 and r["locals"].get("result") == [0] for r in rows)
    require(len(samples) + int(bypass) <= 1, "ambiguous percentage")
    return dict(rows=len(rows), pass_changes=changes, value=value,
                pass_percentage=samples[0] if samples else None,
                status="observed" if samples else "bypassed" if bypass else "unobserved")


def compare(a, b):
    x, y = a["pass_percentage"], b["pass_percentage"]
    return dict(percentage_changed=None if x is None or y is None else x != y,
                return_changed=a["value"] != b["value"])


def report():
    tests, texts, versions = products()
    # One robot per execution. PF and FP are equal-count prefixes of PFF and FPP.
    # Keep the public PPF case even when the bounded trace ends before conversion.
    cases = []
    for i, j, length in ((1, 1, 2), (1, 3, 2), (1, 1, 3), (1, 2, 3),
                          (1, 3, 3), (1, 4, 3), (2, 2, 3)):
        test = tests[i-1]
        robot = test["args"][0][j-1][:length]
        valid = robot.count("P") + robot.count("F")
        expected = 100 * robot.count("P") // valid if valid else 0
        if robot == test["args"][0][j-1]:
            require(expected == test["expected"][j-1], "public expectation drift")
        observed = {k: observe(text, [robot]) for k, text in texts.items()}
        contrasts = {a+"_to_"+b: compare(observed[a], observed[b]) for a, b in
                     (("base", "omit"), ("convert", "both"), ("base", "convert"),
                      ("omit", "both"), ("base", "both"))}
        cases.append(dict(public_position=[i, j], xs=[robot], expected=[expected],
                          observed=observed, contrasts=contrasts))
    return dict(era="e170", mode="renewlong", key="u1", draft=13, donor=4,
                entry=ENTRY, versions=versions, cases=cases)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(report()))
