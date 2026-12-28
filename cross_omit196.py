"""Matched one-call ablation on sealed fit repairs, before any later trim or retention.

Run and check use public data only. Assess reads the pinned exam after complete
replay. Neither branch changes a decision or submits a new product for release.
"""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import Halt, decode, digest, encode, read, require, save_new, version
from cpe.studio import branching, instruments, workshop
from cpe.studio.comparison import Comparison
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts


ROOT = Path("records/e196")
KEYS = ("q1","q2","q3")


def prepare(order,book,calls,choice):
    from cpe.studio import fitting
    from study_fit196 import replay

    graph = Lineage(**book["trial_graph"])
    test, = [n for n in graph.nodes.values() if n["kind"]=="preparation-test"]
    task = test["value"]
    measured = {r:graph.get(r)["value"] for r in task["observations"]}
    locate, = [c for c in calls if c["node"]=="locate" and c["state"]=="ok"]
    base = book["attempts"][choice["base"]-1]
    target = choice["target"]
    full = replay(order,base,test,locate,measured)
    # Keep the selected method, implementation, warnings and tested inputs.
    # Drop the status, actual return and state trace together.
    control = fitting.packet(base,target,choice["method"],[dict(xs=r["xs"]) for r in measured.values()])
    call = calls[choice["used_by"]-1]
    msg = call["message"]
    head = "def "+target+"(xs):\n"
    require(call["node"]=="retry" and call["number"]==choice["used_by"]
            and msg["start"]==head and msg["text"].count(full)==1 and full!=control
            and call["response"]["prompt"]==version(Comparison("baseunit").prompt(msg)),
            "unmatched repair")
    prompt = dict(msg,text=msg["text"].replace(full,control,1))

    # Serialized maps use sorted keys. Recover the actual source order first.
    draft = dict(base,units=branching.files(base["text"],base["trace"]["calls"]))
    require(draft["units"]==base["units"],"unit drift")

    def assemble(reply):
        source = reply if reply.lstrip().startswith(head.rstrip()) else head+reply
        return content(workshop.combine(draft,target,content(source,order)),order)

    prior = [d for d in book["attempts"] if d["calls"]==call["number"] and d["plan"]["route"]!="trim"]
    try:
        original = assemble(call["response"]["text"])
    except Halt as exc:
        require(str(exc)=="unusable draft" and not prior,"unexpected discarded repair")
        return call,prompt,assemble,None
    old, = prior
    require(old["base"]==base["number"] and old["plan"]["target"]==target
            and original==old["text"] and instruments.incident(order,original)==old["screen"],
            "original integration drift")
    return call,prompt,assemble,old


def starts():
    from study_fit196 import binding

    results = decode(read(ROOT/"results.json"))
    for block,seed in (("a",71),("b",83)):
        mode = "basefit"+block
        path = ROOT/(mode+".zip")
        require(digest(read(path))==results["archives"][mode]
                and set(results["arms"][mode])==set(KEYS),"changed fit coverage")
        with ZipFile(path) as archive:
            for key in KEYS:
                choice = binding(ROOT,mode,key).get("selection")
                if not choice or choice["used_by"] is None or not choice["observations"]:
                    continue
                order,book,calls = receipts(ROOT,mode,key)
                call,prompt,assemble,old = prepare(order,book,calls,choice)
                objective = decode(archive.read(key+"/runs/job/objective.json"))
                require(objective["installation"]==Comparison("baseunit").profile
                        and objective["mode"]==mode and objective["seed"]==seed
                        and call["seed"]==seed+call["number"]-1,"equipment drift")
                yield key+"-"+block,order,choice,call,prompt,assemble,old


def public(order,product,screen):
    return dict(product=digest(product.encode()),verdict=screen["verdict"],
                passed=branching.trace(order,screen)["passed"]) if product else None


def run(folder,saved=None):
    result = {}
    for tag,order,choice,call,prompt,assemble,old in starts():
        path = folder/tag
        cached = saved[tag] if saved is not None else decode(read(path)) if path.exists() else None
        require((saved is None and not path.exists()) or type(cached) is dict,"missing record")
        previous = cached["trial"] if cached is not None else None
        require(cached is None or type(previous) is dict,"missing trial")
        row = trial(encode(order),tag,(prompt,call["seed"]),previous,maximum=call["maximum"],
                    assemble=assemble,arm="baseunit",record_unusable=True)
        event, = [e["details"] for e in row["events"] if e["event"]=="Inference"]
        require(event["maximum"]==call["maximum"] and event["seed"]==call["seed"],"allocation drift")
        item = result[tag] = dict(choice=choice,original_call=call["number"],
            original_message=version(call["message"]),original_input=call["response"]["input"],
            original_output=call["response"]["output"],original_ns=call["elapsed_ns"],
            original_step=old["number"] if old else None,
            original=public(order,old["text"],old["screen"]) if old else None,
            omitted=public(order,row["product"],row["public"]),trial=row)
        if cached is None:
            save_new(path,encode(item))
            print(tag,row["input"],row["output"],flush=True)
        else:
            require(encode(item)==encode(cached),"changed trial")
    require(saved is None or encode(saved)==encode(result),"changed cohort")
    return result


def assess(rows,exam):
    from exam_studio import evaluate
    from studio_evidence import snapshot
    from study_movement153 import outcomes

    results = decode(read(ROOT/"results.json"))
    pins = results["criteria"]
    require(set(pins)=={k+".exam.json" for k in KEYS},"exam coverage")
    files = snapshot(exam,pins)
    summary = {}
    for tag,item in rows.items():
        key,block = tag.split("-")
        mode = "basefit"+block
        order,book,_ = receipts(ROOT,mode,key)
        tests = decode(files[key+".exam.json"])
        step = item["original_step"]
        old = book["attempts"][step-1]["text"] if step else ""
        new = item["trial"]["product"]
        pair = summary[tag] = dict(total=sum(map(len,tests.values())))
        passed = {}
        for arm,text in (("original",old),("omitted",new)):
            verdict = evaluate(order,text,tests)
            passed[arm] = outcomes(order,text,tests) if text else None
            pair[arm] = dict(public=item[arm],technical=verdict["verdict"],
                             independent=None if passed[arm] is None else len(passed[arm]))
        if step:
            grade = results["arms"][mode][key]["grades"]["trial"+str(step)]
            require(grade["product"]==item["original"]["product"]
                    and grade["technical"]["verdict"]==pair["original"]["technical"],"grade drift")
        before,after = passed["original"],passed["omitted"]
        if before is not None and after is not None:
            pair.update(gained=len(after-before),lost=len(before-after),kept=len(before & after))
    return summary


if __name__=="__main__":
    cmd,where,*args = sys.argv[1:]
    path = Path(where)
    require(cmd in ("run","check","assess") and len(args)==int(cmd=="assess"),"command")
    if cmd=="run":
        path.mkdir(mode=0o700,exist_ok=True)
        target = path/"sessions.json"
        if target.exists():
            run(path,decode(read(target)))
        else:
            save_new(target,encode(run(path)))
    else:
        saved = decode(read(path))
        require(type(saved) is dict,"missing sessions")
        rows = run(path.parent,saved)
        sys.stdout.buffer.write(encode(rows if cmd=="check" else assess(rows,Path(args[0]))))
