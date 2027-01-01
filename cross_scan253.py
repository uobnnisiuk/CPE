"""After closure only. Use the existing E199 scan with and without a given intermediate."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new
from cpe.studio import bindings
from cross_e108 import trial
from study_outcome import receipts


ROOT = Path("records/e253")
ASSIST = (" For each appointment first determine one departure as signed minutes "
          "relative to midnight of the appointment date. Use that same decision for "
          "both outputs. Do not discard the day before both have used it.")


def run(folder,fixed=None):
    rows = {}
    raw = read(Path("examples/e253/q2.json"))
    for b in "ab":
        order,_,prior = receipts(ROOT,"basepairwork"+b,"q2")
        require(decode(raw)==order and prior[1]["maximum"]==1600,"unexpected comparison")
        for name in (("plain","signed") if b=="a" else ("signed","plain")):
            label = name+"-"+b
            message = bindings.prompt(order)
            if name=="signed":
                message["text"] += ASSIST
            def assemble(reply):
                model = bindings.parse(order,reply)
                return bindings.render(order,model,lengths=False) or ""
            old = None if fixed is None else fixed[label]
            if fixed is not None:
                require(old and old["trial"]["events"],"unrecorded call")
            ticks = cpu()
            record = trial(raw,label,(message,prior[1]["seed"]),old and old["trial"],
                           maximum=1600,arm="baseunit",assemble=assemble,record_unusable=True)
            row = dict(cpu_ns=old["cpu_ns"] if old else cpu()-ticks,trial=record)
            rows[label] = row
            if old is None:
                save_new(folder/label,encode(row))
                print(label,flush=True)
    require(fixed is None or encode(rows)==encode(fixed),"mismatched comparison")
    return rows


def score(rows,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    order = decode(read(Path("examples/e253/q2.json")))
    bank = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    cases = decode(bank["q2.exam.json"])
    total = {}
    for label,row in rows.items():
        good = outcomes(order,row["trial"]["product"],cases)
        total[label] = len(good) if good is not None else None
    return total


if __name__=="__main__":
    op,path,*args = sys.argv[1:]
    path = Path(path)
    if op=="run":
        path.mkdir(mode=0o700)
        save_new(path/"scan.json",encode(run(path)))
    else:
        require(op in ("assess","check"),"operation")
        rows = run(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(rows if op=="check" else score(rows,Path(args[0]))))
