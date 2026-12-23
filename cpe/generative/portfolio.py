"""Public dictionary diagnostics and bounded model settings for the E8 study."""
import json

from ..plant import require, version
from .equipment import passes

TEMPERATURES = (0.35, 0.8, 0.35)


def batch(mode):
    require(mode in ("guide", "sample"), "unapproved strategy")
    return 2 if mode == "guide" else 3


def score(test, spec):
    if passes(test, [spec]):
        return 1.0
    require(test["verdict"] == "Fail" and test["errors"], "no verdict")
    if any("modified input arguments" in row[1] for row in test.get("failures", [])):
        return 0.0
    total = sum(len(t["expected"]) for t in spec["tests"])
    seen = set()
    correct = 0
    for cell in test.get("cells", []):
        i, k = cell["case"], cell["key"]
        require(type(i) is int and 1 <= i <= test["checked"] <= len(spec["tests"])
                and k in spec["tests"][i-1]["expected"] and (i, k) not in seen
                and type(cell["pass"]) is bool and type(cell["actual"]) is str, "invalid rubric")
        seen.add((i, k))
        correct += cell["pass"]
    return correct/(total+1)


def revision(base, spec, code, test):
    """Supply representative counterexamples per output key, without old reasoning."""
    cells = test.get("cells", [])
    errors, counts = {}, {}
    cases = spec["tests"]
    for cell in cells:
        i, key = cell["case"], cell["key"]
        if cell["pass"]:
            counts[key] = counts.get(key, 0)+1
        elif key not in errors:
            errors[key] = dict(example=i, expected=cases[i-1]["expected"][key], actual=cell["actual"][:96])
    stable = sorted(key for key, count in counts.items() if count == len(cases))
    evidence = dict(preserve=stable, first_mismatch=errors, inspector=test["errors"][:1])
    text = (base["text"] + "\nFailed implementation:\n" + code
            + "\nPublic checks (examples numbered from 1): " + json.dumps(evidence, ensure_ascii=False)
            + "\nRepair the logic now. Trace the first mismatch by hand before writing code. "
            "Keep behavior for correct fields. Do not repeat the failed implementation. "
            "Use a different approach where needed. No raise, imports or changes to inputs. "
            "Output the complete replacement body only.")
    return dict(base, text=text)


def selection(index, scores, codes):
    require(0 < len(scores) == len(codes) <= 3 and type(index) is int
            and index == max(range(len(scores)), key=scores.__getitem__), "selection mismatch")
    return dict(winner=index+1, rewards=scores, output=version(codes[index]))
