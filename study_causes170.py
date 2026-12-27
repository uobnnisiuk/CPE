"""Post-seal contrasts on four historical orders. No exam or production entry point."""
from itertools import product
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import branching, instruments, interventions
from study_intervention170 import examine
from study_outcome import receipts
from study_parts168 import run


def restore(row):
    era, mode, key, number = (row[k] for k in ("era", "mode", "key", "donor"))
    require(examine(era, mode, key, number, None) == row, "public pilot drift")
    order, data, _ = receipts(Path("records") / era, mode, key)
    base, donor = (data["attempts"][row[k]-1] for k in ("base", "donor"))
    gained = set(row["after"]) - set(row["before"])
    candidates = list(interventions.interventions(order, base, donor, gained))
    idx = row["first"] - 1
    op, text = candidates[idx]
    entry = row["interventions"][idx]
    require(entry["combined"] and digest(text.encode()) == entry["source"], "candidate drift")
    origin = dict(mode=mode, base=row["base"], donor=number, first=idx+1, operation=op,
                  donor_observation=observe(order, donor["text"]))
    require(origin["donor_observation"]["public"] == row["after"], "donor drift")
    if era == "e169":
        # Remove the same line in the original donor context, including its zero handling.
        reverse, = (s for edit, s in candidates
                    if edit == dict(op, direction="remove"))
        origin["donor_without_append"] = observe(order, reverse)
    return order, base, donor, op["edit"], text, origin


def observe(order, text):
    view = branching.trace(order, instruments.incident(order, text))
    require(all(r["result"] != "unobserved" for r in view["conditions"]), "incomplete replay")
    return dict(source=digest(text.encode()), public=view["passed"],
                differences=[dict(id=r["id"], detail=r["result"]) for r in view["conditions"]
                             if r["result"] != "passed"])


def replace_once(text, old, new):
    require(old and text.count(old) == 1, "ambiguous historical edit")
    return text.replace(old, new)


def contrasts(order, base, donor, edit, combined):
    """Change two factors on the first combined text, keeping the rest fixed."""
    name = edit["unit"]
    a, b = (d["units"][name].splitlines(keepends=True) for d in (base, donor))
    if edit["scope"] == "lines":
        old = "".join(a[slice(*edit["before"])])
        new = "".join(b[slice(*edit["after"])])
    for x, y in product((False, True), repeat=2):
        if name == "act_places":
            # Restore the discarded loop independently of the unused dictionary.
            require("places[-1]" in old and new.strip() == "score_groups = {}", "rank edit")
            text = replace_once(combined, new, (new if y else "") + (old if x else ""))
            yield dict(old_loop=x, dictionary=y), text
        elif name == "session_litres":
            # The advancement block is a separate diff span in the two original units.
            step, skip = a[13], "".join(b[19:23])
            require(step.strip() == "i += 1" and "i = j" in skip and
                    "j - i" in old and "session_sum" in new, "session edit")
            text = replace_once(combined, skip, skip if x else step)
            yield dict(skip_session=x, test_duration=y), replace_once(text, old, old if y else new)
        elif name == "best_switches":
            names = [k for k, use in (("fault_counts", x), ("best_switches", y)) if use]
            yield dict(donor_counts=x, donor_switches=y), interventions.transfer(order, base, donor, names)
        elif name == "cached_pages":
            evict = a[edit["before"][0]-1]
            require(not old and new.strip() == "cache.append(cmd)" and
                    evict.strip() == "cache.pop(0)" and "p != 0" in a[4], "cache edit")
            text = replace_once(combined, evict + new, evict + (new if x else ""))
            clear, = (line for line in b if line == "            cache = []\n")
            yield dict(append_after_eviction=x, clear_all_on_zero=y), replace_once(
                text, a[4], clear if y else a[4])


def probes(name, combined):
    # Hand-derived examples from panel.md and cache.md. Only the input goes to the lab.
    cases = {
        # Empty log: all six flips are equivalent. After [1], flipping 1 turns
        # everything off; each other choice partitions the 15 pairs into 1, 8 and 6.
        "best_switches": [([], [1, 2, 3, 4, 5, 6]), ([1], [2, 3, 4, 5, 6])],
        # Change just the protection command before a flush or an eviction.
        "cached_pages": [([1, 0], []), ([1, -1, 0], [1]),
                         ([1, 2, 3, 4], [2, 3, 4]), ([1, -1, 2, 3, 4], [1, 3, 4])],
    }
    for xs, expected in cases.get(name, []):
        result = run(combined, name, tuple(xs))
        require(result["ok"] and "value" in result, "missing lab observation")
        yield dict(xs=xs, expected=expected, actual=result["value"])


def study(path):
    rows = [r for r in decode(read(path)) if "first" in r]
    require([(r["era"], r["mode"], r["key"], r["donor"]) for r in rows] == [
        ("e140", "isolateunit", "w1", 4), ("e148", "exemplify", "s1", 3),
        ("e165", "replan", "n1", 9), ("e169", "renewlong", "q1", 6),
        ("e169", "comparelong", "q1", 12)], "historical selection drift")
    orders = {}
    for row in rows:
        order, base, donor, edit, text, origin = restore(row)
        grid = [dict(factors=settings, **observe(order, s))
                for settings, s in contrasts(order, base, donor, edit, text)]
        source = digest(text.encode())
        require(len(grid) == 4 and len({v["source"] for v in grid}) == 4 and
                [v["public"] for v in grid if v["source"] == source] ==
                [row["interventions"][row["first"]-1]["public"]], "missing original contrast")
        baseline = observe(order, base["text"])
        require(baseline["public"] == row["before"], "base drift")
        result = dict(key=row["key"], unit=edit["unit"], base=baseline, combined=source,
                      contrasts=grid, combined_probes=list(probes(edit["unit"], text)))
        # Both E169 arms yielded the same intervention. Keep both origins, one order.
        existing = orders.setdefault(row["era"], dict(origins=[], **result))
        require(all(existing[k] == v for k, v in result.items()), "different repeated order")
        existing["origins"].append(origin)
    return orders


if __name__ == "__main__":
    require(len(sys.argv) <= 2, "expected optional public pilot path")
    path = Path(sys.argv[1]) if len(sys.argv) == 2 else Path("records/e170/pilot.json")
    sys.stdout.buffer.write(encode(study(path)))
