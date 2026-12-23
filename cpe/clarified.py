"""Local opt-in E23 worker. One question, owner confirmation, then production."""
import argparse
import json
import os
from pathlib import Path
import time

from .plant import Halt, Plant, audit, decode, digest, encode, folder, read, require, safe_id, save_new, version
from .generative import clarify, plugins, runtime, verify
from .generative.llama import Local


def execute(plant, action, name, source, pool, reply=None):
    start = time.monotonic_ns()
    name = safe_id(name)
    base = (plant, name, source, pool, "diverse")
    receipt = folder(plant.root/"receipts")/(name+".json")
    inquiry = plant.root/".intake-ask"/name
    question = plant.root/"queries"/(name+".json")
    if action == "ask":
        require(reply is None, "unexpected answer")
        ref = clarify.prepare(*base)
        query = decode(read(question))
        require(version(query) == ref["target"], "question mismatch")
        with plant.lock("boundary"):
            plant.check()
            save_new(receipt, encode(dict(ledger=version(audit(inquiry)),
                                          target=ref["target"], spent=time.monotonic_ns()-start)))
        return dict(status=ref["status"], question=ref["target"], args=query["args"])

    require(reply is not None and action in ("produce", "verify"), "owner answer required")
    record = decode(read(receipt))
    require(type(record["spent"]) is int and record["spent"] > 0 and
            record["ledger"] == version(audit(inquiry)) and
            record["target"] == digest(read(question)) == decode(read(inquiry/"summary.json"))["result"],
            "unconfirmed question")
    contract = plant.root/"orders"/(name+".json")
    path = os.getenv("CPE_QA_CONTRACT")
    assurance = None if path is None else Path(path)
    require(assurance is None or assurance.is_absolute(), "QA contract path")
    if action == "verify":
        binding = plant.root/".intake-bind"/name
        audit(binding)
        response = decode(read(reply))
        query = decode(read(question))
        require(response["question"] == record["target"] and query["mode"] == "diverse",
                "unbound response")
        order, method, _ = clarify.finalize(decode(read(source)), decode(read(pool)), query,
                                           response["answer"])
        bound = decode(read(binding/"summary.json"))
        run = plant.lookup(name)
        slots = decode(read(run/"g2.json"))["plugins"]["slots"]
        require(version(order) == digest(read(contract)) == bound["result"] and
                slots["harness"]["id"] == method == bound["route"], "wrong fulfillment")
        return verify.verify(run, contract, order["request"], assurance)

    result = clarify.prepare(*base, reply=reply)
    request = decode(read(contract))["request"]
    selection = plugins.Selection(harness=result["route"])
    expected = digest(read(assurance)) if assurance else None
    elapsed = record["spent"] + time.monotonic_ns() - start
    plant.check()
    with Local("q40") as device:
        row = runtime.submit(plant, name, request, contract, device, route="single",
                             selection=selection, expected_attachment=result["target"],
                             spent_ns=elapsed, assurance=assurance, expected_assurance=expected)
    return dict(row, id=name, route=result["route"], preparation_ns=elapsed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("ask", "produce", "verify"))
    parser.add_argument("name")
    parser.add_argument("source", type=Path)
    parser.add_argument("pool", type=Path)
    parser.add_argument("--reply", type=Path)
    try:
        result = execute(Plant(), **vars(parser.parse_args()))
    except (Halt, ValueError, TypeError, LookupError, OSError, RecursionError) as exc:
        result = dict(status="Blocked", reason=str(exc) if isinstance(exc, Halt) else type(exc).__name__)
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(0 if result["status"] in ("NeedsConfirmation", "Delivered", "Verified") else 2)
