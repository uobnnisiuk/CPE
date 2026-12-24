"""Two real, browser-driven isolated trials. Only project the known synthetic cases."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import grade_e32
from bench_folio import batch
from cpe.folio import control
from cpe.folio.allocation import decide
from cpe.plant import decode, digest, encode, read, require, save_new, version
from cpe_front import contracts, core, effort, folio, joint
from e34_evidence import EXERCISE, STEPS, STATES, layout

MODES = ("solo", "joint")


def transcript(site):
    uri = (site/"front.sqlite3").resolve().as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        rows = list(db.execute("SELECT digest,entry FROM log ORDER BY seq LIMIT 24"))
    require(len(rows) == 22, "not a clean trial")
    last, events, orders = {}, [], []
    origin = decode(rows[0][1])["at"]
    for sha, raw in rows:
        rec = decode(raw)
        obj = rec["value"]
        ident, op = obj["id"], rec["action"]
        old = last.get(ident)
        require(digest(raw) == sha and rec["previous"] == (version(old) if old else "")
                and obj["rev"] == (old["value"]["rev"]+1 if old else 1), "journal chain")
        last[ident] = rec
        if obj.get("role") != "client":
            require(op in ("init", "new"), "not an isolated exercise")
            continue
        if op == "sample":
            orders.append(ident)
        if op == "go":
            require(obj["contract"]["consent"] is True and obj["contract"]["requirements"] == old["value"]["check"]
                    and obj["contract"]["draft"] == old["value"]["draft"]
                    and obj["check"]["installation"] == contracts.installation(), "consent or build drift")
        if op in ("attest", "batch"):
            run = obj["runs"][-1]
            require(run["approval"] == version(run["receipt"])
                    and run["receipt"] == decide(folio.panel(site/"jobs", obj), rec["actor"], run["votes"]),
                    "unbound decision")
        if op == "review":
            run = obj["runs"][-1]
            acceptance, = obj["feedback"]
            require(acceptance["outcome"] == "accept" and acceptance["fit"] and acceptance["useful"]
                    and acceptance["share"] is obj["share"] is False
                    and acceptance["contract"] == run["contract"] == version(obj["contract"])
                    and acceptance["delivery"] == run["result"]["sha256"]
                    and acceptance["qa"] == run["result"]["manifest"], "wrong acceptance")
        events.append(dict(action=op, actor=rec["actor"], role=rec["role"], case=ident, rev=obj["rev"],
                           status=obj["status"], snapshot=version(obj), decision=rec["decision"],
                           offset_ns=rec["at"]-origin,
                           record=sha, previous=rec["previous"]))
    issues = []
    for ident in orders:
        item = last[ident]["value"]
        run, = item["runs"]
        require(item["actor"] == "alice" and item["status"] == "Accepted", "test subjects")
        issues.append({k: run[k] for k in ("approval", "root", "seal", "binding", "contract", "result",
                                          "parents", "waiting_at", "reviewed_at", "until", "burden", "batch")
                       if k in run})
    return dict(installation=contracts.installation(), timeline=events, issuances=issues)


def timeline(doc, mode):
    events = doc["timeline"]
    require(len(events) == 20 and len(doc["issuances"]) == 2 and doc["installation"] == contracts.installation(),
            "wrong exercise or checkout")
    ids = [e["case"] for e in events if e["action"] == "sample"]
    require(len(ids) == len(set(ids)) == 2 and all(e["rev"] <= 6 for e in events[:12]), "orders")
    result = []
    for name, run in zip(ids, doc["issuances"], strict=True):
        rows = [e for e in events if e["case"] == name]
        require(len(rows) == 10, "missing step")
        for n, event in enumerate(rows):
            op = "batch" if mode == "joint" and n == 6 else STEPS[n]
            actor = ("worker", "core") if op in ("start", "prepared", "production") else ("alice", "client")
            if n == 6:
                actor = (folio.REVIEWER, "owner")
            require(event["action"] == op and (event["actor"], event["role"]) == actor
                    and event["status"] == STATES[n] and event["rev"] == n+1
                    and event["previous"] == (rows[n-1]["record"] if n else ""), "execution order")
            expected = None
            if op in ("go", "review", "attest", "batch"):
                expected = dict(revision=n, target=rows[n-1]["snapshot"])
                if op == "batch":
                    expected["batch"] = run["batch"]["pin"]
            require(event["decision"] == expected, "approval target")
        result.append(dict(id=name, rev=6, pin=rows[5]["snapshot"], until=run["until"]))
    offsets = [e["offset_ns"] for e in events]
    require(offsets == sorted(offsets) and offsets[0] >= 0, "timeline timing")
    return result


def check_decisions(mode, cards, runs, browser):
    if mode == "joint":
        card, = joint.cards([("alice", c) for c in cards])
        counts = {s["id"]: len(s["text"]) for s in card["sources"]}
        check = dict(pin=card["pin"], members=[m["id"] for m in card["members"]], checks=len(card["checks"]),
                     negative=0, source_chars=sum(counts.values()),
                     candidate_chars=sum(counts[c["source"]] for c in card["checks"]),
                     at=runs[0]["reviewed_at"], ready=max(r["waiting_at"] for r in runs))
        votes = joint.expand(card, [True]*check["checks"])
        for m, flags in zip(card["members"], votes, strict=True):
            run = next(r for c, r in zip(cards, runs, strict=True) if c["id"] == m["id"])
            require(run["batch"] == check and run["reviewed_at"] == check["at"]
                    and flags == run["votes"], "invalid joint authority")
    else:
        require(all("batch" not in r for r in runs), "unexpected sharing")
    items = [dict(role="client", check=dict(kind="folio"), runs=[r],
                  feedback=[dict(outcome="accept", fit=True, useful=True)]) for r in runs]
    counters = effort.measure(items)
    shown = browser["effort"]
    require(shown == {k: counters[k] for k in shown}
            and browser["automated_input"] == dict(votes=counters["human_votes"], sessions=counters["human_sessions"]),
            "burden projection")
    return counters


def verify(dest, mode, held=None, site=None):
    samples = folio.examples(core.EXAMPLES)
    if held:
        require(digest(read(held)) == batch(33)[1], "wrong independent rubric")
    if site:
        require(held, "independent grade required")
        doc = transcript(site)
        timeline(doc, mode)
        with ZipFile(dest/"evidence.zip", "x") as archive:
            for name in layout(doc):
                path = site/"jobs"/name
                require(path.resolve() == site.resolve()/"jobs"/name, "unexpected path")
                archive.writestr(ZipInfo(name), read(path), compress_type=ZIP_DEFLATED)
        save_new(dest/"decisions.json", encode(doc))
    doc = decode(read(dest/"decisions.json"))
    members = timeline(doc, mode)
    browser = decode(read(dest/"summary.json"))
    require(browser["downloads"] == 2 and browser["mode"] == mode and not browser["errors"]
            and len(browser["orders"]) == 2, "browser interlock")
    runs, cards = doc["issuances"], []
    with TemporaryDirectory() as tmp:
        with ZipFile(dest/"evidence.zip") as archive:
            require(sorted(archive.namelist()) == sorted(layout(doc)) and
                    sum(m.file_size for m in archive.infolist()) < 4000000, "bad package")
            for name in layout(doc):
                file = Path(tmp)/name
                file.parent.mkdir(parents=True, exist_ok=True)
                save_new(file, archive.read(name))
        for i, sample in enumerate(EXERCISE):
            run = runs[i]
            result = run["result"]
            root = Path(tmp)/run["root"]
            job = root/"runs/job"
            raw = samples[sample]["data"]
            view = control.panel(root, raw, run["seal"])
            require(view["principal"] == "alice" and view["ticket"] == run["root"]
                    and view["mode"] == "contrast" and not view["fixed"] and not run["parents"]
                    and run["burden"] == effort.panel_counts(view)
                    and 0 < run["waiting_at"] <= run["reviewed_at"] < run["until"], "misbound offer")
            report = control.verify(root, raw, run["seal"], run["approval"])
            require(report["status"] == "Delivered" and report["reused"] == 0 and
                    all(report[k] == result[k] for k in ("calls", "input_tokens", "output_tokens",
                                                         "assessments", "reused", "tools", "status")),
                    "production replay")
            manifest, g1 = (digest(read(job/name)) for name in ("manifest.json", "g1.json"))
            blob = read(job/"delivery.zip")
            require(manifest == result["manifest"] and g1 == result["g1"]
                    and run["binding"] == version(dict(contract=run["contract"], g1=g1, manifest=manifest)),
                    "release binding")
            flags = [[True] for _ in view["offers"]]
            receipt = decode(read(job/"review.json"))
            require(receipt == decide(view, folio.REVIEWER, flags), "expected singleton approved offers")
            cards.append(dict(**members[i], **view["order"], offers=view["offers"], fixed={}))
            run.update(receipt=receipt, votes=flags)
            if held:
                allowed = decode(read(held))[Path(samples[sample]["filename"]).stem]
                grade = grade_e32._one(job, raw, allowed)
                require(grade["accepted"] and flags == grade_e32.attest(view["order"], view["offers"], allowed),
                        "independent rejection")
            ui = browser["orders"][i]
            require(ui["sample"] == sample and ui["order"] == digest(raw) and ui["independent_inspection"]
                    and ui["share"] is False and ui["accepted"] and ui["calls"] == report["calls"]
                    and ui["votes"] == report["assessments"] and ui["reused"] == 0
                    and ui["offers_sha256"] == digest(json.dumps(view["offers"], separators=(",", ":")).encode())
                    and ui["input_tokens"] == report["input_tokens"] and ui["output_tokens"] == report["output_tokens"]
                    and ui["sha256"] == result["sha256"] == digest(blob)
                    and 0 < ui["pending_ms"] < ui["accepted_ms"] and ui["wall_ns"] == result["wall_ns"],
                    "wrong browser result")
            if site:
                save_new(dest/(sample+".zip"), blob)
            require(read(dest/(sample+".zip")) == blob, "wrong product")
    counters = check_decisions(mode, cards, runs, browser)
    events = doc["timeline"]
    span = events[-1]["offset_ns"] - next(e["offset_ns"] for e in events if e["action"] == "go")
    require(span > 0, "elapsed time")
    print(mode, "pair from first GO until second acceptance, seconds", round(span/1e9, 3))
    print(mode, "PASS", {k: counters[k] for k in ("delivered", "calls", "tokens", "tools", "human_sessions",
                                                  "human_votes", "human_candidate_chars", "human_source_chars", "busy_ms")})
    return counters, [(o["offers_sha256"], o["sha256"]) for o in browser["orders"]]


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--held", type=Path)
    cli.add_argument("--capture", type=Path, help="parent of synthetic solo and joint sites")
    args = cli.parse_args()
    (solo, old), (grouped, new) = [verify(Path("records/e37")/m, m, args.held, args.capture/m if args.capture else None)
                                   for m in MODES]
    require(old == new and all(solo[k] == grouped[k] for k in ("sessions", "votes", "tools", "calls", "tokens"))
            and all(solo[k] > grouped[k] for k in ("human_votes", "human_sessions", "human_source_chars")),
            "unconfirmed benefit")
    print("E37 PASS both gates, decisions and comparison", "+ private regrade" if args.held else "")
