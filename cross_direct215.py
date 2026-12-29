"""E215. One 14B first draft per sealed 4B request, for diagnosis only."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import Halt, decode, digest, encode, read, require, save_new, version
from cpe.studio import instruments
from cpe.studio.comparison import Comparison
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts


ORDERS = ("q1", "q2")
BASE = "baseunita"
LARGE = "largeunit"


def origin(root, key):
    order, book, calls = receipts(root, BASE, key)
    require(order["kind"] == "library" and order["linkage"] == "dag/1" and calls, "order")
    first = calls[0]
    device = Comparison(BASE)
    require(first["node"] == "draft" and first["number"] == 1 and first["state"] == "ok"
            and first["device"] == device.profile["id"] and first["maximum"] == 1600
            and first["seed"] == first["response"]["seed"] == 71
            and first["response"]["prompt"] == version(device.prompt(first["message"])),
            "production request")
    try:
        text = content(first["response"]["text"], order)
    except Halt as exc:
        if str(exc) != "unusable draft":
            raise
        text = ""
    require(not book or book["first"] == text, "production draft")
    return order, first, text


def inference(call):
    event, = [e["details"] for e in call["events"] if e["event"] == "Inference"]
    return event


def collect(root, *, checkpoints=None, archive=None):
    # A missing or malformed replay record must never trigger a fresh inference.
    require((checkpoints is None) != (archive is None), "choose run or replay")
    if archive is not None:
        require(type(archive) is dict and archive.keys() == set(ORDERS), "replay coverage")
    pin = decode(read(root/"results.json"))["archives"][BASE]
    require(digest(read(root/(BASE+".zip"))) == pin, "unsealed archive")
    rows = {}
    for key in ORDERS:
        order, first, _ = origin(root, key)
        path = checkpoints/key if checkpoints is not None else None
        saved = None
        if archive is not None or path.exists():
            saved = archive[key] if archive is not None else decode(read(path))
            require(type(saved) is dict and type(saved["call"]) is dict, "missing call")
        start = cpu()
        call = trial(encode(order), key, (first["message"], first["seed"]),
                     saved["call"] if saved is not None else None, record_unusable=True,
                     maximum=first["maximum"], arm=LARGE)
        elapsed = saved["cpu_ns"] if saved is not None else cpu()-start
        event = inference(call)
        require(type(elapsed) is int and elapsed > 0 and 0 < event["elapsed_ns"] <= call["wall_ns"]
                and event["device"] == Comparison(LARGE).profile["id"]
                and all(event[k] == first[k] for k in ("message", "seed", "maximum", "state")),
                "direct request or duration")
        rows[key] = dict(archive=pin, request=version(first["message"]), cpu_ns=elapsed, call=call)
        if saved is not None:
            require(encode(saved) == encode(rows[key]), "direct replay drift")
        else:
            save_new(path, encode(rows[key]))
            print(key, call["input"], call["output"], call["wall_ns"], flush=True)
    return rows


def assess(root, rows, private):
    from exam_studio import evaluate
    from studio_evidence import snapshot
    from study_movement153 import outcomes

    results = decode(read(root/"results.json"))
    bank = snapshot(private/"e215/exam", results["criteria"])
    scores = {}
    for key in ORDERS:
        order, first, text = origin(root, key)
        cases = decode(bank[key+".exam.json"])
        total = sum(map(len, cases.values()))

        def score(product, event):
            passed = outcomes(order, product, cases)
            formal = evaluate(order, product, cases)
            require(formal["verdict"] != "Pass" or passed is not None and len(passed) == total,
                    "inconsistent pass")
            reply = event["response"]
            return dict(product=digest(product.encode()), public=instruments.incident(order, product)["verdict"],
                        passed=None if passed is None else len(passed), formal=formal,
                        input=reply["input"], output=reply["output"], truncated=reply["limit"],
                        inference_ns=event["elapsed_ns"])

        base = score(text, first)
        grade = results["arms"][BASE][key]["grades"].get("first")
        require(not grade or (grade["product"] == base["product"] and grade["technical"] == base["formal"]),
                "first grade drift")
        row = rows[key]
        large = score(row["call"]["product"], inference(row["call"]))
        large.update(wall_ns=row["call"]["wall_ns"], cpu_ns=row["cpu_ns"])
        scores[key] = dict(cases=total, base=base, large=large)
    return scores


if __name__ == "__main__":
    mode, file, *args = sys.argv[1:]
    path = Path(file)
    if mode == "run":
        destination, = map(Path, args)
        destination.mkdir(mode=0o700, exist_ok=True)
        save_new(destination/"sessions.json", encode(collect(path, checkpoints=destination)))
    else:
        require((mode == "check" and not args) or (mode == "assess" and len(args) == 1), "mode")
        raw = read(path)
        data = collect(path.parent, archive=decode(raw))
        require(encode(data) == raw, "record bytes")
        if mode == "assess":
            data = assess(path.parent, data, Path(args[0]))
        sys.stdout.buffer.write(encode(data))
