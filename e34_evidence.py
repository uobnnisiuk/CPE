"""Read-only export/replay of the two synthetic browser orders, never a site backup."""
import argparse
from contextlib import closing
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

import grade_e32
from bench_folio import batch
from cpe.folio import control, memory
from cpe.folio.allocation import decide
from cpe.plant import decode, digest, encode, read, require, save_new, version
from cpe_front import contracts, core, folio

STEPS = ("new", "sample", "check", "go", "start", "prepared", "attest", "start", "production", "review")
STATES = ("Draft", "Draft", "Ready", "Queued", "Running", folio.WAIT, "Queued", "Running", "Delivered", "Accepted")
EXERCISE = ("dossier", "remix")
PREP = "events.jsonl decision.json g1.json g2.json g3.json instance.json manifest.json objective.json summary.json"
JOB = PREP+" candidate.zip delivery.zip evidence.json gate.json permit.json review.json"


def transcript(site):
    # Project decisions only. No access file, database, chats, draft notes or votes are copied.
    uri = (site/"front.sqlite3").resolve().as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        rows = list(db.execute("SELECT digest,entry FROM log ORDER BY seq LIMIT 25"))
    require(len(rows) == 24, "unexpected exercise")
    events = []
    last = {}
    orders = []
    for sha, raw in rows:
        rec = decode(raw)
        obj = rec["value"]
        ident, op = obj["id"], rec["action"]
        old = last.get(ident)
        require(digest(raw) == sha and rec["previous"] == (version(old) if old else "")
                and obj["rev"] == (old["value"]["rev"]+1 if old else 1), "journal chain")
        last[ident] = rec
        if obj.get("role") != "client":
            require(op in ("init", "new"), "not a clean trial")
            continue
        if op == "sample":
            orders.append(ident)
        if op in ("go", "review", "attest", "withdraw"):
            require(rec["decision"] == dict(revision=obj["rev"]-1, target=version(old["value"])), "wrong target")
        if op == "go":
            require(obj["contract"]["consent"] is True and obj["contract"]["requirements"] == old["value"]["check"]
                    and obj["contract"]["draft"] == old["value"]["draft"]
                    and obj["check"]["installation"] == contracts.installation(), "consent or build drift")
        if op == "attest":
            run = obj["runs"][-1]
            require(run["approval"] == version(run["receipt"])
                    and run["receipt"] == decide(folio.panel(site/"jobs", obj), rec["actor"], run["votes"]),
                    "unbound decision")
        if op == "review":
            run = obj["runs"][-1]
            receipt = obj["feedback"][-1]
            require(receipt["outcome"] == "accept" and receipt["fit"] and receipt["useful"]
                    and receipt["share"] == obj["share"] == (ident == orders[0])
                    and receipt["contract"] == run["contract"] == version(obj["contract"])
                    and receipt["delivery"] == run["result"]["sha256"] and receipt["qa"] == run["result"]["manifest"],
                    "wrong acceptance")
        if op in ("withdraw", "withdraw-dependent"):
            require((obj.get("withdrawn") and not obj["share"]) if op == "withdraw" else obj["invalidated"],
                    "withdrawal interlock")
        events.append(dict(action=op, actor=rec["actor"], role=rec["role"], case=ident, rev=obj["rev"],
                           status=obj["status"], snapshot=version(obj), decision=rec["decision"],
                           record=sha, previous=rec["previous"]))
    issuances = []
    for ident in orders:
        item = last[ident]["value"]
        run, = item["runs"]
        require(item["actor"] == "alice" and item["status"] == "Accepted", "test subjects")
        issuances.append({k: run[k] for k in ("approval", "root", "seal", "binding", "contract", "result", "parents")})
    return dict(installation=contracts.installation(), timeline=events, issuances=issuances)


def layout(doc):
    for issue in doc["issuances"]:
        ticket = issue["root"]
        require(re.fullmatch("r-[a-f0-9]{16}", ticket), "unexpected room")
        yield ticket+"/input.json"
        for phase, inventory in (("prepare", PREP), ("job", JOB)):
            for name in inventory.split():
                yield f"{ticket}/runs/{phase}/{name}"


def timeline(doc):
    events = doc["timeline"]
    require(len(events) == 22 and len(doc["issuances"]) == 2
            and doc["installation"] == contracts.installation(), "use the matching E34 checkout")
    ids = [events[n]["case"] for n in (0, 10)]
    require(ids[0] != ids[1], "orders")
    roles = dict(attest=("management", "owner"), **{"withdraw-dependent": ("system", "core")})
    for i, name in enumerate(ids):
        rows = events[i*10:i*10+10]+[events[21-i]]
        for n, event in enumerate(rows):
            op = STEPS[n] if n < 10 else ("withdraw-dependent" if i else "withdraw")
            default = ("worker", "core") if op in ("start", "prepared", "production") else ("alice", "client")
            require(event["action"] == op and event["role"] == roles.get(op, default)[1]
                    and event["actor"] == roles.get(op, default)[0] and event["case"] == name
                    and event["status"] == (STATES[n] if n < 10 else "Accepted")
                    and event["rev"] == n+1 and event["previous"] == (rows[n-1]["record"] if n else ""),
                    "timeline divergence")
            if op in ("go", "review", "attest", "withdraw"):
                require(event["decision"] == dict(revision=n, target=rows[n-1]["snapshot"]), "approval binding")
    return ids


def verify(dest, held=None, site=None):
    samples = folio.examples(core.EXAMPLES)
    if held:
        require(digest(read(held)) == batch(33)[1], "wrong independent rubric")
    if site:
        require(held, "independent grade required")
        doc = transcript(site)
        timeline(doc)
        with ZipFile(dest/"evidence.zip", "x") as archive:
            for name in layout(doc):
                path = site/"jobs"/name
                require(path.resolve() == site.resolve()/"jobs"/name, "unexpected path")
                archive.writestr(ZipInfo(name), read(path), compress_type=ZIP_DEFLATED)
        save_new(dest/"decisions.json", encode(doc))
    doc = decode(read(dest/"decisions.json"))
    ids = timeline(doc)
    browser = decode(read(dest/"summary.json"))
    require(browser["downloads"] == 2 and browser["withdrawn"] is True and not browser["errors"]
            and browser["dependent_download"] == 409 and len(browser["orders"]) == 2, "browser interlock")
    with TemporaryDirectory() as tmp:
        with ZipFile(dest/"evidence.zip") as archive:
            require(sorted(archive.namelist()) == sorted(layout(doc)) and
                    sum(m.file_size for m in archive.infolist()) < 4000000, "bad package")
            for name in layout(doc):
                file = Path(tmp)/name
                file.parent.mkdir(parents=True, exist_ok=True)
                save_new(file, archive.read(name))
        bank = memory.Bank("front")
        parents = {}
        for i, sample in enumerate(EXERCISE):
            run = doc["issuances"][i]
            result = run["result"]
            ticket = run["root"]
            root = Path(tmp)/ticket
            job = root/"runs/job"
            raw = samples[sample]["data"]
            view = control.panel(root, raw, run["seal"])
            require(view["principal"] == "alice" and view["ticket"] == ticket and view["mode"] == "contrast"
                    and run["parents"] == parents, "misbound offer")
            report = control.verify(root, raw, run["seal"], run["approval"], inherited=bank)
            require(report["status"] == "Delivered" and report["reused"] == (3 if i else 0)
                    and decode(read(job/"review.json"))["reviewer"] == folio.REVIEWER
                    and all(report[k] == result[k] for k in ("calls", "input_tokens", "output_tokens",
                                                            "assessments", "reused", "tools", "status")),
                    "production replay")
            manifest, g1 = (digest(read(job/name)) for name in ("manifest.json", "g1.json"))
            blob = read(job/"delivery.zip")
            require(manifest == result["manifest"] and g1 == result["g1"]
                    and run["binding"] == version(dict(contract=run["contract"], g1=g1, manifest=manifest)),
                    "release binding")
            if held:
                allowed = decode(read(held))[Path(samples[sample]["filename"]).stem]
                grade = grade_e32._one(job, raw, allowed)
                flags = grade_e32.attest(view["order"], view["offers"], allowed, view["fixed"])
                require(grade["accepted"] and version(decide(view, folio.REVIEWER, flags)) == run["approval"],
                        "independent rejection")
            ui = browser["orders"][i]
            require(ui["sample"] == sample and ui["order"] == digest(raw) and ui["independent_inspection"]
                    and ui["share"] == (i == 0) and ui["accepted"] and ui["calls"] == report["calls"]
                    and ui["votes"] == report["assessments"] and ui["inherited"] == report["reused"]
                    and ui["tokens"] == report["input_tokens"]+report["output_tokens"]
                    and ui["sha256"] == result["sha256"] == digest(blob)
                    and 0 < ui["pending_ms"] < ui["delivered_ms"] and ui["wall_ns"] == result["wall_ns"],
                    "wrong browser result")
            if site:
                save_new(dest/(sample+".zip"), blob)
            require(read(dest/(sample+".zip")) == blob, "wrong product")
            if i == 0:
                parents[ids[0]] = bank.add(root, raw, run["seal"], run["approval"])
        bank.withdraw(parents[ids[0]])
        require(not bank.resolve("alice", view["order"], control.inputs(root, raw)), "withdrawal drift")
    print("E34 PASS: decisions, scoped reuse, both deliveries, replay, withdrawal",
          "+ independent regrade" if held else "")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--held", type=Path)
    cli.add_argument("--capture", type=Path)
    args = cli.parse_args()
    verify(Path("records/e34"), args.held, args.capture)
