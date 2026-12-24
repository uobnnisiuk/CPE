"""Recheck archived E49 cap diagnostics without the model or hidden judgments."""
from cpe.plant import decode, read, require, version
from cpe.studio.runtime import allocation
from extend_caps import RECORDS, assess, capped, instruments, work


class Recheck:
    calls = 0

    def tool(self, role, need, order, candidate):
        require(role == "L1" and need == work.CHECK, "diagnostic only")
        self.calls += 1
        return instruments.incident(order, candidate)


def check(report):
    items = capped()
    limits = allocation("room")
    require(report["protocol"] == "extend-caps/1" and report["source_sha256"] == version(items)
            and report["limits"] == limits and report["occurrences"] == 8
            and report["unique"] == len(items), "cohort")
    meter = Recheck()
    rows = report["rows"]
    for item, row in zip(items, rows, strict=True):
        require(all(row[k] == item[k] for k in ("original", "actor", "sources", "node")), "binding")
        old, new = item["original"], row["response"]
        maximum = limits["per_call"] if item["actor"] == "L1" else 384
        require(all(old[k] == new[k] for k in ("input", "seed", "prompt"))
                and row["maximum"] == maximum and 0 <= new["output"] <= maximum
                and row["prefix"] is new["text"].startswith(old["text"]), "response")
        for key, result in (("before", old), ("after", new)):
            require(row[key] == assess(meter, item, result["text"]), key)
    usage = report["totals"]
    require(usage["calls"] == len(rows) <= limits["calls"]
            and usage["tools"] == meter.calls <= limits["tools"]
            and report["elapsed_ns"] <= limits["seconds"]*10**9
            and usage["output_tokens"] <= limits["output"]
            and usage["output_tokens"] + usage["input_tokens"] <= limits["tokens"], "limits")
    for kind in ("input", "output"):
        require(usage[kind+"_tokens"] == sum(row["response"][kind] for row in rows), kind)


if __name__ == "__main__":
    check(decode(read(RECORDS/"e49/extended.json")))
    print("E49: sources, replay pairs, diagnostics and usage verified")
