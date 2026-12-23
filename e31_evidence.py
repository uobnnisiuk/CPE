"""Publish and replay only the E31 synthetic browser exercise, never a site backup.

The installation is read-only. Re-verification uses a temporary Plant and the
matching checkout, without login secrets, a running service or model weights.
The journal and seals prove consistency, not authorship or model semantics.
"""
import argparse
from contextlib import closing
from io import BytesIO
import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo

from cpe.generative.llama import Local
from cpe.plant import Halt, Plant, decode, digest, encode, read, require, version
from cpe_front import advice, contracts as ct, core, improve

# Only these user inputs and the registered demo lot may be made public.
QUESTIONS = {
    "expand": "開発票を担当別に整理し、朝会の準備を短くしたい。別の活用案も考えてください。",
    "narrow": "先ほどの案を踏まえ、今回の納品と将来候補を分けてください。",
    "analyst": "納品品質を維持し、開発票の手直しと呼出回数を減らせますか。",
}
REVIEW = dict(outcome="accept", fit=True, useful=True, score=5, note="担当別の配分と工数を確認しました。")
PRODUCT = ("decision delivery evidence g1 g2 g3 gate instance objective permit summary validity").split()
ADVISOR = ["input", "summary"]
EXPERIMENT = ["proposal", "review", "approval", "effect"]
OPS = core.examples()["ops"]
ATTACHMENT = dict(name=OPS["filename"], size=len(OPS["data"]), sha256=digest(OPS["data"]))


def same(actual, expected, label):
    require(version(actual) == version(expected), label)


def snapshot(source):
    database = source/"front.sqlite3"
    require(database.is_file() and not database.is_symlink(), "installation")
    records = []
    sql = "SELECT id,rev,prev,digest,entry FROM log ORDER BY seq LIMIT 101"
    with closing(sqlite3.connect(database.resolve().as_uri()+"?mode=ro", uri=True)) as conn:
        for ident, rev, prev, sha, raw in conn.execute(sql):
            record = decode(raw)
            row = record["value"]
            require((row["id"], row["rev"], record["previous"], version(record)) ==
                    (ident, rev, prev, sha) and digest(raw) == sha, "journal storage")
            records.append(record)
    require(read(source/"inputs"/ATTACHMENT["sha256"]) == OPS["data"], "attachment")
    return records


def layout(records):
    """Derive every allowed path from the exercise. Never glob private data or extract ZIP paths."""
    require(1 <= len(records) <= 100, "unexpected journal size")
    names = set()

    def job(token):
        require(re.fullmatch("r-[0-9a-f]{16}", token), "job id")
        return "jobs/"+token+"/"

    def ledger(base, names_in_run):
        names.update(base+f for f in ["manifest.json", "events.jsonl", *(k+".json" for k in names_in_run)])

    for record in records:
        item = record["value"]
        if record["action"] == "chat":
            ledger(job(item["path"])+"runs/advice/", ADVISOR)
        elif record["action"] == "go":
            base = job(item["path"])
            names.add(base+"input.json")
            ledger(base+"runs/job/", PRODUCT)
        elif record["action"] == "experiment":
            base = job(item["path"])+"runs/"
            for arm in ("control", "shadow"):
                ledger(base+arm+"/", PRODUCT)
            ledger(base+"imp/", EXPERIMENT)
        elif record["action"] in ("measure", "rollback") and item["id"] != "site":
            ledger(job(item["path"])+"runs/job/", PRODUCT)
    return names


def pack(source):
    rows = snapshot(source)
    files = {"journal.json": encode(rows)}
    for name in sorted(layout(rows)):
        path = source/name
        require(path.resolve() == source.resolve()/name, "job path")
        files[name] = read(path)
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        for name, raw in files.items():
            require(not re.search(rb'(?i)(?:access\.json|front\.sqlite|/home/|/tmp/|/root/|/Users/|'
                                  rb'authorization:|bearer |"csrf"|"password"|"token"|"cookie"|"api_key")', raw),
                    "non-public field")
            archive.writestr(ZipInfo(name), raw, compress_type=ZIP_DEFLATED)
    return data.getvalue()


def unpack(data, root):
    with ZipFile(BytesIO(data)) as package:
        require(len(package.infolist()) < 200 and sum(i.file_size for i in package.infolist()) <= 4_000_000,
                "size bounds")
        rows = decode(package.read("journal.json"))
        names = layout(rows)
        require(sorted(package.namelist()) == sorted(names | {"journal.json"}), "archive inventory")
        for name in names:
            path = root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(package.read(name))
    return rows


def room(root, token):
    require(re.fullmatch("r-[0-9a-f]{16}", token) and (root/token).is_dir(), "unregistered room")
    return root/token


def inspect_advice(root, prior, turn):
    speaker = prior["thinking"]
    context = advice.context(prior)
    path = room(root, prior["path"])/"runs/advice"
    info = {k: digest(read(path/k)) for k in ("input.json", "events.jsonl", "summary.json")}
    require(version(info) == turn["record"] == digest(read(path/"manifest.json")), "advice seal")
    message = decode(read(path/"input.json"))
    require(message["text"].startswith(advice.PROMPTS[speaker]) and message["format"] == "json",
            "advisor prompt")
    same(json.loads(message["text"].split("\n", 1)[1]), context, "advisor context")
    rows = [decode(line) for line in read(path/"events.jsonl").splitlines()]
    require([(r["event"], r["sender"], r["to"]) for r in rows] ==
            [("generate", "L1", "XRI"), ("Inference", "XRI", "L1"), ("summary", "L3", "DB")]
            and rows[2]["details"]["sha256"] == info["summary.json"], "advice trace")
    event = rows[1]["details"]
    response = event["response"]
    usage = decode(read(path/"summary.json"))
    device = Local("q40")
    require(event["node"] == "advice" and event["state"] == "ok" and event["message"] == message
            and event["device"] == device.profile["id"] and event["seed"] == response["seed"] == 71
            and response["prompt"] == version(device.prompt(message)) and usage["calls"] == 1
            and usage["input_tokens"] == response["input"] == event["count"]
            and 0 < usage["output_tokens"] == response["output"] <= event["maximum"] <= 160
            and usage["inference_ns"] == event["elapsed_ns"], "advice accounting")
    answer = decode(response["text"].encode())
    require(set(answer) == {"idea"} and 0 < len(answer["idea"].strip()) <= 400, "advice response")
    expected = dict(who=speaker, text=answer["idea"].strip(), source="Qwen3 4B", context=version(context),
                    calls=1, tokens=usage["input_tokens"]+usage["output_tokens"], record=version(info))
    if speaker == "analyst":
        facts = prior["facts"]
        expected.update(observed=facts["source"], text=(
            f'観測　納品{facts["delivered"]}/{facts["trials"]}件、手直し{facts["rework"]}回、'
            f'設備呼出{facts["calls"]}回。検収{facts["reviews"]}件。\n仮説・提案　'+expected["text"][:380]))
    same(turn, expected, "advice presentation")
    return dict(speaker=speaker, job=prior["path"], **usage)


def public_draft(item, suggestions):
    d = item["draft"]
    require(item["reason"] in ("", "独立検証を通過し、採用判断を待っています")
            and d["note"] in suggestions | {""}, "unknown note")
    if item["role"] == "client":
        require(d["goal"] in ("", OPS["name"], QUESTIONS["expand"]) and d["request"] in ("", OPS["request"], QUESTIONS["expand"])
                and d["attachment"] in (None, ATTACHMENT) and set(d["future"]) <= suggestions
                and not any(d[k] for k in ("assumptions", "excluded", "open", "deadline")), "unknown draft")
    else:
        require(d["goal"] in ("", QUESTIONS["analyst"]) and d["trial"] == improve.proposal(), "unknown trial")


def history(root, records):
    # Rebuild all decisions against their exact *preceding* state. The two site
    # configuration events point to the improvement case, not to a second vote.
    current, last, actions = {}, {}, {}
    decisions, observations, suggestions = [], [], set()
    for record in records:
        item, op, role = record["value"], record["action"], record["role"]
        key = item["id"]
        prior = current.get(key, {})
        require(record.keys() == {"action", "actor", "role", "at", "value", "decision", "previous", "protocol"}
                and record["protocol"] == 1 and item["rev"] == prior.get("rev", 0)+1
                and record["previous"] == last.get(key, ""), "journal chain")
        if op == "init":
            require(not current and key == "site" and role == record["actor"] == "system", "initialization")
        elif op in ("start", "inspect", "production", "advice", "experiment-result", "measured"):
            require((role, record["actor"]) == ("core", "worker"), "worker authority")
        else:
            require(record["actor"] == "alice" and role == ("owner" if key == "site" else item["role"])
                    and op in ct.BOTH | (ct.OWNER if role == "owner" else ct.CLIENT), "authority")
        decision = record["decision"]
        if op in ct.DECISIONS:
            linked = key == "site" and op in ("apply", "rollback")
            target = current[decision["change"]] if linked else prior
            expected = dict(revision=target["rev"], target=version(target))
            if linked:
                expected.update(change=target["id"])
            same(decision, expected, "approval binding")
            decisions.append(dict(id=key, action=op, actor=record["actor"], role=role, at=record["at"], **expected))
        else:
            require(decision is None, "unapproved action")
        if key == "site":
            expected = dict(prior, rev=item["rev"]) if prior else dict(
                id="site", rev=1, stopped=False, generation=1, strategy=improve.BASE, active=None)
            if op in ("stop", "resume"):
                expected["stopped"] = op == "stop"
            if op in ("apply", "rollback"):
                expected.update(generation=prior["generation"]+1,
                                strategy=improve.TRIAL if op == "apply" else improve.BASE,
                                active=decision["change"] if op == "apply" else None)
            same(item, expected, "site transition")
        else:
            require(item["actor"] == "alice" and item["role"] in ("owner", "client")
                    and not current["site"]["stopped"], "case owner")
            public_draft(item, suggestions)
            if op == "chat":
                same(item["chat"], prior["chat"]+[dict(who="user", text=QUESTIONS[item["thinking"]])],
                     "unrecognized question")
            elif op == "advice":
                turn = item["chat"][-1]
                observations.append(inspect_advice(root, prior, turn))
                suggestions.add(turn["text"])
                same(item["chat"][:-1], prior["chat"], "chat history")
            else:
                same(item["chat"], prior.get("chat", []), "unexpected chat")
            if op in ("go", "experiment"):
                require(prior["status"] == "Ready", "unchecked decision")
                contract = ct.freeze(prior, current["site"], "alice")
                contract["at"] = item["contract"]["at"]
                same(item["contract"], contract, "frozen version")
                same(contract["requirements"], item["check"], "preflight pin")
                require(item["check"]["installation"] == ct.installation()
                        and item["check"]["generation"] == current["site"]["generation"], "release pin")
            elif "contract" in prior:
                same(item["contract"], prior["contract"], "changed contract")
            if "contract" in item:
                same(item["draft"], item["contract"]["draft"], "changed draft")
            if op == "review":
                review = ct.feedback(prior, "alice", REVIEW)
                same(item["feedback"], [dict(review, at=item["feedback"][0]["at"])], "acceptance")
            else:
                require(not item["feedback"], "unexpected acceptance")
        actions.setdefault(key, []).append(op)
        current[key], last[key] = item, version(record)
    require([r["speaker"] for r in observations] == ["expand", "narrow", "analyst"], "advisor roles")
    require(actions["site"] == ["init", "apply", "rollback", "stop", "resume"]
            and current["site"]["generation"] == 3 and not current["site"]["stopped"]
            and current["site"]["active"] is None and current["site"]["strategy"] == improve.BASE, "site")
    require(len(current) == 5, "demo inventory")
    return current, actions, decisions, observations


def production(root, orders, actions):
    products, runs = [], []
    spec = core.check(OPS["request"], OPS["filename"], OPS["data"])
    for generation, (order, strategy) in enumerate(zip(orders, (improve.BASE, improve.TRIAL, improve.BASE),
                                                       strict=True), 1):
        expected = ["go", "start", "inspect", "production"] + (["review"] if generation == 1 else [])
        events = actions[order["id"]]
        require(events[events.index("go"):] == expected and
                order["status"] == ("Accepted" if generation == 1 else "Delivered"), "production path")
        contract = order["contract"]
        same(contract["deployment"], dict(generation=generation, strategy=strategy), "installed generation")
        same(contract["requirements"], dict(**spec, installation=ct.installation(), generation=generation),
             "inspection contract")
        require(contract["draft"]["request"] == OPS["request"] and
                contract["draft"]["attachment"] == ATTACHMENT and len(order["runs"]) == 1, "lot")
        run = order["runs"][0]
        path = room(root, run["root"])
        result = core.verify(path, OPS["request"], OPS["filename"], OPS["data"], strategy)
        same(run["result"], dict(result, wall_ns=run["result"]["wall_ns"]), "independent product inspection")
        require(result["status"] == "Delivered" and run["contract"] == version(contract)
                and run["binding"] == version(dict(contract=run["contract"], g1=result["g1"],
                                                    manifest=result["manifest"])), "delivery binding")
        products.append(read(path/"runs/job/delivery.json"))
        runs.append(dict(id=order["id"], job=run["root"], generation=generation,
                         strategy=strategy, contract=run["contract"], **run["result"]))
    require(len(set(products)) == 1 and runs[0]["calls"] == runs[2]["calls"] > runs[1]["calls"], "live change")
    first = orders[0]
    feedback = first["feedback"]
    require(feedback[0]["delivery"] == digest(products[0]) and feedback[0]["qa"] == runs[0]["manifest"],
            "feedback binding")
    return products[0], runs, feedback


def improvement(root, owner, actions, first):
    events = actions[owner["id"]]
    require(events[events.index("experiment"):] ==
            ["experiment", "experiment-result", "adopt", "apply", "measure", "measured", "rollback", "measured"]
            and owner["status"] == "RolledBack", "approval order")
    same(owner["facts"], ct.summarize([first]), "operations and acceptance feedback")
    require(owner["contract"]["requirements"]["facts"] == version(owner["facts"]), "analysis binding")
    proof = improve.verify(room(root, owner["lab"]), owner["contract"]["draft"]["trial"])
    same(owner["experiment"], proof, "IMP replay")
    require(proof["eligible"], "ineligible trial")
    for generation, (effect, expected) in enumerate(zip(owner["effects"], (proof["after"], proof["before"]),
                                                       strict=True), 2):
        check = improve._verified(Plant(room(root, effect["job"])), "job", expected["strategy"])
        require(all(check[k] == expected[k] for k in ("status", "sha256", "calls", "rework")), "effect mismatch")
        same(effect, dict(check, matched=True, generation=generation, job=effect["job"]), "effect evidence")
    return dict(id=owner["id"], lab=owner["lab"], trial=proof, effects=owner["effects"], facts=owner["facts"])


def replay(data):
    with TemporaryDirectory() as temp:
        root = Path(temp)
        records = unpack(data, root)
        jobs = root/"jobs"
        state, actions, decisions, observations = history(jobs, records)
        cases = [item for key, item in state.items() if key != "site"]
        orders = [case for case in cases if case["role"] == "client"]
        owner, = [case for case in cases if case["role"] == "owner"]
        product, runs, feedback = production(jobs, orders, actions)
        imp = improvement(jobs, owner, actions, orders[0])
        summary = dict(protocol=1, lot="ops", installation=ct.installation(), evidence_sha256=digest(data),
                       records=len(records), site=state["site"], production=runs, improvement=imp,
                       model=Local("q40").profile, advice=observations, trials=ct.summarize(orders))
        return {"summary.json": encode(summary), "delivery.json": product, "feedback.json": encode(feedback),
                "decisions.json": encode(decisions)}


def export(source, dest):
    require(not dest.is_symlink() and (not dest.exists() or not any(dest.iterdir())), "nonempty destination")
    data = pack(source)
    outputs = replay(data)
    dest.mkdir(parents=True, exist_ok=True)
    for name, raw in {"evidence.zip": data, **outputs}.items():
        with (dest/name).open("xb") as stream:
            stream.write(raw)


def verify(dest):
    data = read(dest/"evidence.zip")
    for name, expected in replay(data).items():
        require(read(dest/name) == expected, "summary or public artifact changed")
    print("Verified E31: 3 orders, 1 acceptance, 3 advisor traces, IMP pair, activation, measurement, rollback, stop/resume.")


def verify_software(dest):
    """Separate clean installation, public software example only. Never import the product."""
    example = core.examples()["software"]
    files = {"runs/job/"+name for name in (
        "decision.json delivery.zip events.jsonl evidence.json first.py g1.json g2.json g3.json gate.json "
        "instance.json manifest.json objective.json permit.json summary.json").split()}
    with TemporaryDirectory() as temp, ZipFile(dest/"software.zip") as z:
        room = Path(temp)
        require(sorted(z.namelist()) == sorted(files | {"journal.json", "input.json"})
                and sum(f.file_size for f in z.infolist()) <= 2_000_000, "software inventory")
        records = decode(z.read("journal.json"))
        order = ["init", "new", "sample", "check", "go", "start", "inspect", "production"]
        require([r["action"] for r in records] == order, "software sequence")
        site = records[0]["value"]
        previous = ""
        for i, record in enumerate(records[1:], 1):
            item = record["value"]
            require(record["previous"] == previous and item["rev"] == i
                    and item["id"] == records[1]["value"]["id"] and item["actor"] == "alice"
                    and item["role"] == "client" and record["protocol"] == 1
                    and (record["actor"], record["role"]) ==
                    (("alice", "client") if i <= 4 else ("worker", "core")), "software history")
            previous = version(record)
        ready = records[3]["value"]
        same(records[4]["decision"], dict(target=version(ready), revision=ready["rev"]), "software GO")
        require(ready["status"] == "Ready" and item["status"] == "Delivered"
                and ready["check"]["installation"] == ct.installation() and not site["stopped"]
                and ready["draft"]["request"] == example["request"]
                and ready["draft"]["attachment"]["sha256"] == digest(example["data"])
                and z.read("input.json") == example["data"], "software terms")
        contract = ct.freeze(ready, site, "alice")
        contract["at"] = item["contract"]["at"]
        for record in records[4:]:
            same(record["value"]["contract"], contract, "software contract")
        for name in files | {"input.json"}:
            child = room/name
            child.parent.mkdir(parents=True, exist_ok=True)
            child.write_bytes(z.read(name))
        run, = item["runs"]
        result = core.verify(room, example["request"], example["filename"], example["data"])
        same(run["result"], dict(result, wall_ns=run["result"]["wall_ns"]), "software QA")
        require(run["contract"] == version(contract) and run["binding"] == version(dict(
            contract=version(contract), g1=result["g1"], manifest=result["manifest"]))
            and result["status"] == "Delivered" and result["sha256"] == digest(read(dest/"delivery.zip")),
            "software release")
    print("Verified E31 software: GO, Qwen3 record, isolated public tests, QA, permit and download.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    publish = commands.add_parser("export")
    publish.add_argument("source", type=Path)
    publish.add_argument("dest", type=Path)
    commands.add_parser("verify").add_argument("dest", type=Path)
    commands.add_parser("software").add_argument("dest", type=Path)
    args = parser.parse_args()
    if args.command == "software":
        return verify_software(args.dest)
    if args.command == "export":
        export(args.source, args.dest)
    verify(args.dest)


if __name__ == "__main__":
    try:
        main()
    except Halt as exc:
        raise SystemExit("E31 evidence rejected: "+str(exc)) from None
    except (OSError, sqlite3.Error, BadZipFile, ValueError, TypeError, LookupError, AttributeError) as exc:
        raise SystemExit("E31 evidence unreadable or incomplete ("+type(exc).__name__+")") from None
