"""Account for the superseded E139 prefix without using any draft for acceptance."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import audit, decode, digest, encode, read, require


def costs(base):
    source = Path("examples/e139")
    cohort = digest(read(source/"manifest.json"))
    modes = decode(read(source/"manifest.json"))["modes"]
    out = {}
    for mode in modes:
        run = base/"live"/mode
        ticket = decode(read(run/"r1.json"))
        job = run/"r1/runs/job"
        audit(job)
        require(ticket["cohort"]==cohort and ticket["mode"]==mode and ticket["key"]=="r1"
                and ticket["manifest"]==digest(read(job/"manifest.json"))
                and read(run/"r1/input.json")==read(source/"r1.json"),"wrong interrupted run")
        summary = decode(read(job/"summary.json"))
        def calls(blob):
            return [{k:v for k,v in e["details"].items() if k!="elapsed_ns"}
                    for e in map(decode,blob.splitlines()) if e["event"]=="Inference"]
        prior = calls(read(job/"events.jsonl"))
        with ZipFile(Path("records/e139")/(mode+".zip")) as z:
            same = prior==calls(z.read("r1/runs/job/events.jsonl"))
        require(len(prior)==summary["calls"] and not (run/"r2.json").exists(),"unexpected coverage")
        out[mode] = dict(same_inferences=same, manifest=ticket["manifest"],
                         elapsed_ns=ticket["elapsed_ns"],
                         **{k:summary[k] for k in ("calls","tools","input_tokens","output_tokens")})
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(encode(costs(Path(sys.argv[1]))))
