"""Independent evidence audit for the frozen experiment, with no CPE imports."""
from collections import Counter
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import zipfile


def h(data):
    return sha256(data).hexdigest()


def v(value):
    return h((json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2)+"\n").encode())


def unique(pairs):
    assert len(pairs) == len(dict(pairs))
    return dict(pairs)


def load(data):
    return json.loads(data, object_pairs_hook=unique)


def inspect(path, lot, success, record=None):
    assert not path.is_symlink() and all(p.is_file() and not p.is_symlink() for p in path.iterdir())
    raw = {p.name: p.read_bytes() for p in path.iterdir()}
    check_ledger(raw, path.name, lot, success, record)


def check_ledger(raw, run, lot, success, record):
    manifest = raw.pop("manifest.json")
    assert load(manifest) == {n: h(b) for n, b in raw.items()}
    summary = load(raw["summary.json"])
    if record:
        assert h(manifest) == record["manifest"]
        for key in ("status", "calls", "recoveries", "rework", "inferences"):
            assert summary[key] == record[key]
        assert summary["first_pass"] == record["first"]
    events = [load(row) for row in raw["events.jsonl"].splitlines()]
    assert all(r["seq"] == n and r["run"] == run for n, r in enumerate(events, 1))
    assert sum(r["channel"] == "resource" for r in events) == summary["calls"]
    if not success:
        assert summary["status"] == "Blocked"
        assert {"delivery.zip", "permit.json", "gate.json"}.isdisjoint(raw)
        assert all(e["event"] not in {"Permitted", "Delivered"} for e in events)
        return
    base = Path("records/e2/runs") / lot
    assert raw["delivery.zip"] == (base/"delivery.zip").read_bytes()
    pkg = h(raw["delivery.zip"])
    keys = "objective g1 g2 g3 evidence gate permit instance decision".split()
    obj, a, b, c, e, g, t, i, d = [load(raw[k+".json"]) for k in keys]
    original = load((base/"g1.json").read_bytes())
    assert all(a[k] == original[k] for k in ("contract", "request", "sources", "ac"))
    assert a["inputs"]["attachment"] == original["inputs"]["attachment"]
    with zipfile.ZipFile(io.BytesIO(raw["delivery.zip"])) as z:
        assert sorted(z.namelist()) == a["contract"]["products"]
        data = {n: z.read(n) for n in z.namelist()}
    assert c["artifacts"] == {k: h(x) for k, x in data.items()}
    target = v(c["artifacts"])
    assert a["parent"] == v(obj) and b["g1"] == v(a) and i["g2"] == c["g2"] == v(b)
    assert e["g1"] == v(a) and e["g3"] == v(c) and e["inspector"] == a["inputs"]["inspector"]
    assert e["target"] == target and e["package"] == pkg
    if record and record["arm"] == "A":
        assert e["result"]["verdict"] == "Pass" and g["evidence"] == v(e)
        assert t == dict(gate=v(g), package=pkg)
        return
    assert e["predicates"] == a["inputs"]["properties.py"]
    for answer in (e["result"], e["properties"]):
        assert answer["verdict"] == "Pass" and answer["errors"] == []
        assert sorted(answer["checked"]) == sorted(data)
    assert g == dict(evidence=v(e), package=pkg, target=target) and t == dict(gate=v(g), package=pkg)
    assert i["id"] == run and i["nodes"] == dict.fromkeys(b["steps"], "Accepted")
    assert summary["status"] == "Delivered" and d == dict(next="Continue", value=1, summary=v(summary))
    replies = [r for r in events if r["sender"] == "XRI"]
    assert [r["details"]["call"] for r in replies] == list(range(1, summary["calls"]+1))
    assert [(r["event"], r["details"]["output"]) for r in replies if r["to"] == "QA"] == [
        ("verify", v(e["result"])), ("properties", v(e["properties"]))]
    done = {}
    for row in events:
        if row["event"] == "StageAccepted":
            info = row["details"]
            n = info["node"]
            assert n not in done
            step, lineage = b["steps"][n], c["lineage"][n]
            assert lineage["parents"] == {k: done[k] for k in step["deps"]}
            response = replies[lineage["call"]-1]
            assert response["seq"] < row["seq"] and response["event"] == step["device"]
            assert response["details"]["device"] == lineage["device"] == info["device"]
            assert response["details"]["output"] == lineage["output"] == info["target"]
            done[n] = info["target"]
    assert done.keys() == c["lineage"].keys() == b["steps"].keys()-{"qa"}
    assert all(done[k] == v(x.decode()) for k, x in data.items())
    phases = "Produced Inspected evidence gate ProductAccepted permit Permitted Delivered".split()
    assert [r["event"] for r in events if r["event"] in phases] == phases
    details = {r["event"]: r["details"] for r in events}
    assert details["Inspected"] == dict(pass_all=True, target=target)
    assert details["Delivered"]["package"] == pkg and details["Permitted"]["permit"] == v(t)
    assert [r["details"]["action"] for r in events if r["event"] == "authorized"] == [
        *("accept-"+n for n in done), "integrate", "accept", "authorize", "provide"]


def main(out):
    results = load((out/"measurements.json").read_bytes())
    records = results["records"]
    assert results["baseline"] == "8540af12ef5909913fca28aa7a46982e8c1b91e7"
    assert len(records) == len({r["run"] for r in records}) == 38
    counts = Counter((r["arm"], r["lot"], r["mode"]) for r in records)
    for lot in ("maintenance", "expense"):
        inspect(out/"runs"/lot, lot, True)
        for arm in "AB":
            for mode in ("normal", "malformed", "timeout"):
                assert counts[arm, lot, mode] == 3
        assert counts["B", lot, "swap"] == 1
    inspect(out/"runs/unsupported", None, False)
    repeats = {}
    with zipfile.ZipFile(out/"repeats.zip") as z:
        for name in z.namelist():
            run, file = name.split("/")
            files = repeats.setdefault(run, {})
            assert file not in files
            files[file] = z.read(name)
    for r in records:
        lot, mode, arm = r["lot"], r["mode"], r["arm"]
        ok = mode == "normal" or arm == "B"
        assert (r["status"] == "Delivered") == ok
        assert r["first"] == (mode in ("normal", "swap"))
        assert (r["verify_ns"] > 0) == ok and r["elapsed_ns"] > 0
        assert r["inferences"] == 2 and r["calls"] <= 256
        ref = Path("records/e2/runs")/lot/"delivery.zip"
        assert r["package"] == (h(ref.read_bytes()) if ok else None)
        if r["run"].endswith("-1"):
            inspect(out/"runs"/r["run"], lot, ok, r)
        else:
            check_ledger(repeats.pop(r["run"]), r["run"], lot, ok, r)
    assert not repeats
    print("PASS 38 measurements and ledgers, two CLI deliveries and one rejection")
    for arm in "AB":
        rows = [r for r in records if r["arm"] == arm and r["mode"] != "swap"]
        print(arm, "n", len(rows), "first", sum(r["first"] for r in rows),
              "verified", sum(bool(r["package"]) for r in rows),
              "calls", sum(r["calls"] for r in rows))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("usage: python3 -I -B audit_e3.py RESULTS_DIR")
    main(Path(sys.argv[1]))
