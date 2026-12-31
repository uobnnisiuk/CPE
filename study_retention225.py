"""Post hoc: do paired proposal gains survive the ordinary retention gate?"""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cpe.plant import Guard, Ledger, Plant, audit, decode, encode, read, require, save_new, version
from cpe.studio import runtime


def study(exam=None):
    dest = Path("records/e225")
    known = decode(read(dest/"known.json"))
    withdrawn = decode(read(dest/"withdraw.json"))
    raw = read(Path("examples/e222/q1.json"))
    order = decode(raw)
    if exam:
        from studio_evidence import snapshot
        from study_movement153 import outcomes
        pins = decode(read(Path("records/e222/results.json")))["criteria"]
        tests = decode(snapshot(exam,pins)["q1.exam.json"])
    result = {}
    for mode,data in known.items():
        item = withdrawn[mode]
        i = item["slot"]-1
        calls = [e for e in data["events"] if e["event"]=="Inference"]
        replacement, = [e for e in item["call"]["events"] if e["event"]=="Inference"]
        require(calls[i]["details"]["seed"]==replacement["details"]["seed"],"wrong slot")
        calls[i] = replacement
        device = runtime.adapter(mode)
        tape = runtime.Transcript(device.profile,calls,adapter=device)
        with TemporaryDirectory() as tmp:
            p = Path(tmp)
            save_new(p/"input.json",raw)
            log = Ledger(Plant(p),"job")
            cell = runtime.Studio(Guard(log,runtime.Sources(p)),tape,mode)
            with patch("cpe.studio.construct.repair_facts",return_value=None):
                stats = runtime.execute(cell,order)
            log.seal()
            audit(log.path)
            book = decode(read(log.path/"g3.json"))["material"]
            require(book and not tape.rows and stats["calls"]==len(calls),"diverged")
            step, = [t for t in book["attempts"] if t["calls"]==i+1]
            require(step["text"]==item["call"]["product"] and step["base"]==item["active"],
                    "counterfactual drift")
            record = dict(withdrawn=step["number"],selected_after=step["selected"],
                          final=book["attempts"][-1]["selected"],product=version(book["current"]),
                          same_final=version(book["current"])==data["steps"][data["steps"][-1]["selected"]-1]["product"],
                          costs={k:stats[k] for k in ("calls","tools","input_tokens","output_tokens")})
            if exam:
                hits = outcomes(order,book["current"],tests)
                record["independent"] = None if hits is None else len(hits)
            result[mode] = record
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]) if len(sys.argv)>1 else None)))
