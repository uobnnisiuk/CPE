"""Matched first calls from E249. Only 'run' can request new inference."""
from pathlib import Path
import sys
from time import monotonic_ns
from zipfile import ZipFile

from bench_playbook import cpu
from cpe.plant import Halt, decode, digest, encode, read, require, save_new, version
from cpe.studio import branching, instruments
from cpe.studio.comparison import Comparison
from cpe.studio.work import content
from cross_e108 import trial

BASE = Path("records/e249")
PREFIX = "Do not use sets. Use deterministic operations only.\n"
MODEL = Comparison("baseunit")


def verify_call(call, msg, seed):
    response = call["response"]
    require(call["message"] == msg and call["state"] == "ok" and call["number"] == 1
            and call["device"] == MODEL.profile["id"] and call["maximum"] == 1600
            and call["seed"] == response["seed"] == seed
            and response["prompt"] == version(MODEL.prompt(msg))
            and call["count"] == response["input"] and 0 <= response["output"] <= 1600
            and call["elapsed_ns"] > 0, "first call mismatch")


def plans():
    archives = decode(read(BASE/"results.json"))["archives"]
    for key in ("q1", "q2"):
        raw = read(Path("examples/e249")/(key+".json"))
        order = instruments.validate(decode(raw))
        msg = branching.instructions(order)
        full = dict(msg, text=PREFIX+msg["text"])
        require(branching.stable_request(order, "unit", msg["text"]) == full["text"], "prefix")
        for arm, seed in (("baseunita", 71), ("baseunitb", 83)):
            path = BASE/(arm+".zip")
            require(digest(read(path)) == archives[arm], "archive")
            with ZipFile(path) as z:
                job = key+"/runs/job/"
                require(raw == z.read(key+"/input.json") and
                        decode(z.read(job+"g1.json"))["order"] == order, "G1")
                obj = decode(z.read(job+"objective.json"))
                require(obj["installation"] == MODEL.profile and obj["mode"] == arm
                        and obj["seed"] == seed, "equipment")
                events = map(decode, z.read(job+"events.jsonl").splitlines())
                call = next(e["details"] for e in events if e["event"] == "Inference")
                first = decode(z.read(job+"g3.json"))["material"]["attempts"][0]
            verify_call(call, full, seed)
            require(call["node"] == "draft" and first["number"] == 1
                    and first["text"] == content(call["response"]["text"], order), "draft")
            notice = dict(arm=arm, archive=archives[arm], call=call, public=first["screen"])
            yield f"{key}-{seed}", raw, msg, seed, notice


def inference(record):
    call, = [e["details"] for e in record["events"] if e["event"] == "Inference"]
    return call


def collect(root, sealed=None):
    pairs = {}
    for name, raw, msg, seed, notice in list(plans()):
        path = root/name
        saved = None
        if sealed is not None or path.exists():
            saved = sealed["pairs"][name] if sealed is not None else decode(read(path))
            require(saved and saved["plain"]["events"], "missing receipt")
        start = cpu()
        # Keep the response in the Inference event. The empty trial product
        # cannot execute it or bind the receipt to one process's set order.
        record = trial(raw, name, (msg, seed), saved["plain"] if saved else None,
                       maximum=1600, arm="baseunit", assemble=lambda _: "")
        spent = saved["cpu_ns"] if saved else cpu()-start
        call = inference(record)
        verify_call(call, msg, seed)
        require(type(spent) is int and spent > 0 and record["product"] == ""
                and record["wall_ns"] >= call["elapsed_ns"], "trial receipt")
        item = dict(g1=version(decode(raw)), notice=notice, cpu_ns=spent,
                    plain=record, response=version(call["response"]))
        if saved:
            require(encode(saved) == encode(item), "changed pair")
        else:
            save_new(path, encode(item))
            print(name, flush=True)
        pairs[name] = item
    totals = {k:sum(p["plain"][k] for p in pairs.values()) for k in ("input","output","wall_ns")}
    totals.update(cpu_ns=sum(p["cpu_ns"] for p in pairs.values()), calls=len(pairs))
    data = dict(model=MODEL.profile, pairs=pairs, new_totals=totals)
    require(sealed is None or encode(data) == encode(sealed), "response replay")
    return data


def observe(data):
    rows = {}
    wall, start = monotonic_ns(), cpu()
    for name, pair in data["pairs"].items():
        order = instruments.validate(decode(read(Path("examples/e249")/(name.split("-")[0]+".json"))))
        require(version(order) == pair["g1"], "order drift")
        rows[name] = {}
        for arm, call in (("notice",pair["notice"]["call"]), ("plain",inference(pair["plain"]))):
            try:
                source = content(call["response"]["text"], order)
            except Halt as exc:
                if str(exc) != "unusable draft":
                    raise
                rows[name][arm] = dict(issue=str(exc), reports=[])
                continue
            reports = [instruments.incident(order, source) for _ in range(8)]
            rows[name][arm] = dict(sha256=digest(source.encode()), reports=reports,
                                   distinct=len(set(map(version, reports))))
    return dict(receipts=version(data), pairs=rows, cpu_ns=cpu()-start, wall_ns=monotonic_ns()-wall)


if __name__ == "__main__":
    action, filename = sys.argv[1:]
    path = Path(filename)
    if action == "run":
        path.mkdir(mode=0o700, exist_ok=True)
        require(not (path/"notice.json").exists(), "already sealed")
        save_new(path/"notice.json", encode(collect(path)))
    else:
        require(action in ("check", "observe"), "unknown action")
        saved = decode(read(path))
        require(type(saved) is dict and saved.get("pairs"), "missing seal")
        data = collect(path.parent, saved)
        sys.stdout.buffer.write(encode(data if action == "check" else observe(data)))
