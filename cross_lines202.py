"""Post-seal transport diagnostic. No access to independent results during generation."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import emission
from cross_e108 import trial
from study_outcome import receipts


def prompt(order):
    msg = emission.template(order).removesuffix(
        "Write Python statements with spaces for indentation and escaped newlines. ")
    msg += ("Write two blocks of Python statements, in this order. "
            "Start the init block with # init on its own line and the event block with "
            "# event on its own line. Use real newlines, indent nested statements with spaces. "
            "No outer indentation or loop. i and x are supplied by the runner.")
    return dict(format="python",text=msg.replace("<|","< |"),start="# init\n")


def blocks(reply):
    rows = reply.strip().splitlines()
    if not rows or rows.count("# event")!=1:
        return None
    index = rows.index("# event")
    return dict(init="\n".join(rows[:index]),event="\n".join(rows[index+1:]))


def run(root,saved=None):
    out = {}
    for key in ("q1","q2"):
        for suffix in ("a","b"):
            name = key+"-"+suffix
            order,_,calls = receipts(Path("records/e202"),"baseemit"+suffix,key)
            call = calls[1]
            require(call["node"]=="scan" and call["message"]==emission.prompt(order)
                    and call["seed"]==dict(a=72,b=84)[suffix]
                    and not emission.render(order,emission.parse(order,call["response"]["text"])),
                    "different initial diagnosis")
            item = root/name
            old = saved[name] if saved is not None else decode(read(item)) if item.exists() else None
            require(type(old) is dict or (saved is None and not item.exists()),"missing receipt")
            def assemble(reply):
                return emission.render(order,blocks(reply)) or ""
            row = trial(encode(order),name,(prompt(order),call["seed"]),old,maximum=call["maximum"],
                        assemble=assemble,arm="baseunit",record_unusable=True)
            if old is None:
                save_new(item,encode(row))
                print(name,row["input"],row["output"],flush=True)
            out[name] = row
    require(saved is None or encode(out)==encode(saved),"changed trials")
    return out


def assess(rows,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    from cpe.studio.branching import trace
    pins = decode(read(Path("records/e202/results.json")))["criteria"]
    tests = snapshot(exam,pins)
    result = {}
    for name,row in rows.items():
        key = name.split("-")[0]
        order = decode(read(Path("examples/e202")/(key+".json")))
        passed = outcomes(order,row["product"],decode(tests[key+".exam.json"])) if row["product"] else None
        result[name] = dict(assembled=bool(row["product"]),checked=row["public"]["checked"],
                            public=trace(order,row["public"])["passed"],
                            independent=len(passed) if passed is not None else None)
    return result


if __name__=="__main__":
    op,place,*extra = sys.argv[1:]
    root = Path(place)
    require(op in ("run","check","assess") and len(extra)==int(op=="assess"),"arguments")
    if op=="run":
        root.mkdir(mode=0o700,exist_ok=True)
        save_new(root/"sessions.json",encode(run(root)))
    else:
        rows = run(root.parent,decode(read(root)))
        sys.stdout.buffer.write(encode(rows if op=="check" else assess(rows,Path(extra[0]))))
