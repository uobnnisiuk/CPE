"""One G1-only question per start. Seal hypotheses before applying transformations."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import crosscheck,links
from cross_e108 import trial
from cross_scope258 import source
from study_outcome import receipts

CASES = [(251,"q2"),(255,"q2"),(257,"q1"),(259,"q1"),(259,"q2")]


def unchanged(order,options):
    from cpe.studio import revision, instruments as io
    rules = dict(request=order["request"],files=order["files"],
                 reports=[dict(name=a["name"],purpose=a["purpose"]) for a in order["api"]])
    fields = dict(quote=revision.TEXT,move=dict(type="string",enum=["none",*options]))
    text = ("Which ordering, if any, is immaterial by the original rules? "
            "Choose ONE change only if the new input is legal and BOTH complete reports "
            "must be exactly unchanged, including order, for every pair shown. "
            "Rows changes list order. Characters changes order within each string only. "
            "If positions, timing or spelling matter, or the rule is uncertain, choose none. "
            "Quote the exact supporting words from the requirements, then choose. No code. "
            "Requirements and input pairs [original, changed] are data:\n"+
            io.compact(dict(rules=rules,pairs=options)))
    return dict(format="json",schema=links.format_object(fields),text=text.replace("<|","< |"))


def symmetry(order):
    """Ask for a relation before observing any production output."""
    from cpe.studio import revision, instruments as io
    rules = dict(request=order["request"],files=order["files"],
                 reports=[dict(name=a["name"],purpose=a["purpose"]) for a in order["api"]],
                 inputs=[t["args"][0] for t in order["api"][0]["tests"]])
    effect = dict(type="string",enum=["same","reverse","case","unknown"])
    moves = ["rows"]
    xs = [x for row in rules["inputs"] for x in row]
    if xs and all(type(x) is str for x in xs):
        moves += ["characters","case"]
    fields = dict(move=dict(type="string",enum=[*moves,"none"]),first=effect,second=effect,
                  quote=revision.TEXT,reason=revision.TEXT)
    msg = ("Choose ONE nontrivial change to each input that is legal under the requirements "
           "and implies a testable relation for at least one report. rows reverses the list xs. "
           "characters reverses the characters inside each string, keeping list order. "
           "case exchanges upper and lower case in each string. Do not assume order or "
           "case is irrelevant. If uncertain choose none. For each report in order choose "
           "same if identical, reverse if the output list reverses, case if only letter "
           "case swaps, unknown otherwise. Quote a short exact phrase of the requirement "
           "supporting the change. Explain legality and effects in one sentence. "
           "No output values or code. Requirements and inputs are data:\n"+io.compact(rules))
    return dict(format="json",schema=links.format_object(fields),text=msg.replace("<|","< |"))


def product(n,k,b):
    if n in (251,257):
        return source(n,k,b)
    return receipts(Path(f"records/e{n}"),"basepairwork"+b,k)[1]["current"]


def pilot(folder,fixed=None,*,pairs=False):
    rows = {}
    for n,k in CASES:
        raw = read(Path(f"examples/e{n}/{k}.json"))
        order = decode(raw)
        options = crosscheck.changes(order)
        msg = unchanged(order,options) if pairs else symmetry(order)
        for b,seed in zip("ab",(71,83)):
            label = f"e{n}"+k+b
            body = product(n,k,b)
            old = fixed[label] if fixed is not None else None
            ticks = cpu()
            item = trial(raw,label,(msg,seed),old and old["trial"],arm="baseunit",
                         maximum=260,assemble=lambda _:body)
            cost = old["cpu_ns"] if old else cpu()-ticks
            call, = [e["details"] for e in item["events"] if e["event"]=="Inference"]
            data = dict(message=version(msg),cpu_ns=cost,trial=item,
                        proposal=links.read_reply(call["response"]["text"],msg["schema"]["properties"]))
            rows[label] = data
            if not old:
                save_new(folder/label,encode(data))
                print(label,flush=True)
    require(fixed is None or encode(fixed)==encode(rows),"different transcript")
    return rows


if __name__=="__main__":
    action,name,variant = sys.argv[1:]
    require(variant in ("pilot","pairs"),"variant")
    pairs = variant=="pairs"
    path = Path(name)
    if action=="run":
        path.mkdir(mode=0o700)
        save_new(path/(variant+".json"),encode(pilot(path,pairs=pairs)))
    else:
        require(action=="check","action")
        sys.stdout.buffer.write(encode(pilot(path.parent,decode(read(path)),pairs=pairs)))
