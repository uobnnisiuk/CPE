"""Known-order acquisition trial. No delivery or access to an answer during generation."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import experience, workshop
from cross_e108 import trial
from study_outcome import receipts
from study_movement153 import outcomes
from studio_evidence import snapshot


def run(folder, saved=None):
    result = {}
    for suffix, seed in (("a",71), ("b",83)):
        order, _, calls = receipts(Path("records/e190"), "baseunit"+suffix, "q2")
        message = dict(format="python", text=workshop.brief(order).replace("<|", "< |"))
        require(message == calls[0]["message"] and calls[0]["seed"] == seed, "different starting prompt")
        card = experience.prepared(order)
        for treatment in (("plain","scan") if suffix=="a" else ("scan","plain")):
            key = treatment+suffix
            path = folder/key
            old = saved[key] if saved is not None else decode(read(path)) if path.exists() else None
            require((saved is None and not path.exists()) or type(old) is dict,"missing receipt")
            msg = experience.advise(card if treatment=="scan" else None, message)
            row = trial(encode(order),key,(msg,seed),old,maximum=1600,arm="baseunit",
                        record_unusable=True)
            if old is None:
                save_new(path,encode(row))
                print(key,row["input"],row["output"],flush=True)
            result[key] = row
    require(saved is None or encode(saved)==encode(result),"changed known-order trial")
    return result


def assess(rows, exam):
    root = Path("records/e190")
    held = snapshot(exam,decode(read(root/"results.json"))["criteria"])
    tests = decode(held["q2.exam.json"])
    summary = {}
    for key,row in rows.items():
        order, data, _ = receipts(root,"baseunit"+key[-1],"q2")
        passed = outcomes(order,row["product"],tests)
        current = row["public"]
        summary[key] = dict(matches_previous=row["product"]==data["first"],
            public=len(workshop.branching.trace(order,current)["passed"]),
            private=None if passed is None else len(passed))
    return summary


if __name__ == "__main__":
    cmd, path, *rest = sys.argv[1:]
    path = Path(path)
    if cmd=="run":
        path.mkdir(mode=0o700,exist_ok=True)
        save_new(path/"pilot.json",encode(run(path)))
    else:
        require(cmd in ("check","assess"),"mode")
        rows = run(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(rows if cmd=="check" else assess(rows,Path(rest[0]))))
