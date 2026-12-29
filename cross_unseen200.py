"""Post-seal E200 diagnostic. Omit only the report from the first model edit.

No new acceptance, retention, fallback or retry. A repeated product is assessed
as the earlier exact text. An unrenderable proposal has no product to grade.
"""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, save_new, version
from cpe.studio import bindings, foldwork, instruments
from cpe.studio.comparison import Comparison
from cross_e108 import trial
from cross_omit196 import KEYS, public
from study_fold200 import binding, render
from study_outcome import receipts


ROOT = Path("records/e200")


def prepare(order,book,calls,scans):
    first,edit = scans[:2]
    drafts = book["attempts"]
    step = edit["base"]
    source = drafts[step-1]
    initial = calls[first["call"]-1]
    model = bindings.parse(order,initial["response"]["text"])
    call = calls[edit["call"]-1]
    msg = call["message"]
    screen = source["screen"]
    require(first["step"]==step and initial["node"]=="scan" and call["node"]=="change-scan"
            and render(order,model)==source["text"] and first["model"]==version(model)
            and msg==foldwork.revision(order,model,screen)
            and call["response"]["prompt"]==version(Comparison("baseunit").prompt(msg)),
            "unmatched edit")
    report = "\nObserved failures: "+instruments.compact(screen["errors"][:3])[:1250]
    report = report.replace("<|","< |")
    require(msg["text"].count(report)==1,"ambiguous report boundary")
    prompt = dict(msg,text=msg["text"].replace(report,"",1))

    def assemble(reply):
        _,revised = foldwork.update(model,reply)
        return render(order,revised) or ""

    def describe(reply,product,check):
        slot,revised = foldwork.update(model,reply)
        require(product==assemble(reply),"product drift")
        same = next((d for d in drafts if d["calls"]<call["number"] and d["text"]==product),None)
        status = "invalid" if not product else "repeat" if same else "test"
        return dict(slot=slot,status=status,model=version(revised) if revised else None,
                    repeat_of=same["number"] if same else None,public=public(order,product,check))

    reply = call["response"]["text"]
    product = assemble(reply)
    screen = instruments.incident(order,product) if product else None
    original = describe(reply,product,screen)
    require(all(original[k]==edit[k] for k in ("slot","status","model")),"original proposal drift")
    ref = edit.get("step",original["repeat_of"])
    if ref:
        prior = drafts[ref-1]
        require(prior["text"]==product and prior["screen"]==screen,"original screen drift")
    return call,prompt,assemble,describe,original


def starts():
    results = decode(read(ROOT/"results.json"))
    for block,seed in (("a",71),("b",83)):
        mode = "basefold"+block
        path = ROOT/(mode+".zip")
        require(digest(read(path))==results["archives"][mode]
                and set(results["arms"][mode])==set(KEYS),"changed fold coverage")
        with ZipFile(path) as archive:
            for key in KEYS:
                scans = binding(ROOT,mode,key).get("scans",[])
                if len(scans)<2:
                    continue
                order,book,calls = receipts(ROOT,mode,key)
                call,prompt,assemble,describe,original = prepare(order,book,calls,scans)
                objective = decode(archive.read(key+"/runs/job/objective.json"))
                require(objective["installation"]==Comparison("baseunit").profile
                        and objective["mode"]==mode and objective["seed"]==seed
                        and call["seed"]==seed+call["number"]-1,"equipment drift")
                yield key+"-"+block,order,scans[:2],call,prompt,assemble,describe,original


def run(folder,saved=None):
    result = {}
    for tag,order,scans,call,prompt,assemble,describe,original in starts():
        path = folder/tag
        cached = saved[tag] if saved is not None else decode(read(path)) if path.exists() else None
        require((saved is None and not path.exists()) or type(cached) is dict,"missing record")
        previous = cached["trial"] if cached is not None else None
        require(cached is None or type(previous) is dict,"missing trial")
        row = trial(encode(order),tag,(prompt,call["seed"]),previous,maximum=call["maximum"],
                    assemble=assemble,arm="baseunit",record_unusable=True)
        event, = [e["details"] for e in row["events"] if e["event"]=="Inference"]
        require(event["maximum"]==call["maximum"] and event["seed"]==call["seed"]
                and event["message"]==prompt,"allocation drift")
        omitted = describe(event["response"]["text"],row["product"],row["public"])
        item = result[tag] = dict(base=scans[0]["step"],base_model=scans[0]["model"],
            original_call=call["number"],original_message=version(call["message"]),
            original_input=call["response"]["input"],original_output=call["response"]["output"],
            original_ns=call["elapsed_ns"],original_step=scans[1].get("step"),
            original=original,omitted=omitted,trial=row)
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
        mode = "basefold"+block
        order,book,_ = receipts(ROOT,mode,key)
        tests = decode(files[key+".exam.json"])
        step = item["original_step"] or item["original"]["repeat_of"]
        old = book["attempts"][step-1]["text"] if step else ""
        new = item["trial"]["product"]
        pair = summary[tag] = dict(total=sum(map(len,tests.values())))
        passed = {}
        for arm,text in (("original",old),("omitted",new)):
            verdict = evaluate(order,text,tests)["verdict"] if text else None
            passed[arm] = outcomes(order,text,tests) if text else None
            pair[arm] = dict(**item[arm],technical=verdict,
                             independent=None if passed[arm] is None else len(passed[arm]))
        if step:
            grade = results["arms"][mode][key]["grades"]["trial"+str(step)]
            require(grade["product"]==item["original"]["public"]["product"]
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
