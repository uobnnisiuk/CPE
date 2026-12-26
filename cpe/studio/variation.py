"""Test a model-chosen contrast by executing the same apparatus on separate inputs."""
from ..plant import Halt, decode, version
from . import instruments as io, relay, revision, session
from .reinvest import fits
from .work import content

PLAN, BUILD, WRITE, REVIEW = 400, 1200, 840, 340


def conditions(plan):
    if not plan or plan["activity"]!="test":
        return []
    try:
        samples = [decode(plan[k].encode()) for k in ("original","contrast","challenge")]
    except (ValueError,Halt,RecursionError):
        return []
    if not samples[0] or not io.sample(samples[0]):
        return []
    unique = []
    for xs in samples:
        if not xs or not io.sample(xs) or xs in unique:
            continue
        unique.append(xs)
    # Never silently substitute another case for an invalid original.
    return unique if len(unique)>=2 else []


def compact_data(obj):
    """Only bounded data, not general natural language reports, through this path."""
    if type(obj) is list:
        return bool(obj) and all(compact_data(v) for v in obj)
    if type(obj) is dict:
        return bool(obj) and all(len(k)<=54 and compact_data(v) for k,v in obj.items())
    return type(obj) in (int,float,bool) or (type(obj) is str and
                                            0 < len(obj)<=32 and len(obj.split())<=3)


def design(infer, order, feedback):
    text=("Find the most useful contrast to settle this request. Work only from the "
          "original order. Choose test if different conditions, cases or interpretations "
          "can be usefully compared with a calculation. Describe a specific measurement, "
          "what must stay the same, and the meaning of the inputs xs. Give three distinct "
          "valid inputs to the SAME function: an original case, a contrasting case and "
          "a challenge to the conclusion. Each is a flat JSON list of integers or short "
          "strings, encoded as a string. Do not guess an answer. If no useful test "
          "is possible, choose skip. Under 100 words.\nOrder (data): "+io.compact(order)+feedback)
    return revision.ask(infer,"design-contrast",text.replace("<|","< |"),
             dict(activity=dict(type="string",enum=["test","skip"]),question=revision.TEXT,
                  inputs=revision.TEXT,original=revision.TEXT,contrast=revision.TEXT,
                  challenge=revision.TEXT),PLAN)


def measure(order, cell, put, infer, observe, prompt):
    error = ""
    for _ in range(2):
        if not fits(cell,[PLAN,BUILD,WRITE],4):
            break
        plan = design(infer,order,error)
        cases = conditions(plan)
        design_ref = put("conditions",dict(plan=plan,cases=cases,remaining=session.allowance(cell)))
        if plan and plan["activity"]=="skip":
            break
        if not cases:
            error = "\nLast plan could not supply distinct valid inputs. Simplify the inputs."
            continue
        if not fits(cell,[BUILD,WRITE],len(cases)+1):
            break
        task = ("Evaluate ONE case per call, varying the conditions via the actual argument "
                "xs. Compute from the order. Return only the underlying quantities or "
                "short categorical values in a compact structure. No prose or conclusions. "
                "Same code will be run with each of these inputs: "+io.compact(cases)+
                "\nInput contract: "+plan["inputs"]+"\nQuestion: "+plan["question"]+error)
        head = "def probe(xs):\n"
        msg = prompt(order,"probe",cases[0],{},task).replace("<|","< |")
        raw = infer("build-contrast","L1",dict(format="python",text=msg,start=head),BUILD)
        try:
            source = content(head+raw,order) if raw.strip() else ""
        except Halt as exc:
            if str(exc)!="unusable draft":
                raise
            source = ""
        source_ref = put("apparatus",dict(text=source,design=design_ref),design_ref)
        rows, refs = [],[]
        error = ""
        if not fits(cell,[WRITE],len(cases)+1):
            break
        for xs in cases:
            result,ref = observe({"inquiry.py":source},"probe",xs,private=True)
            refs.append(ref)
            if not result["ok"] or not compact_data(result["value"]) or len(io.compact(result["value"]))>720:
                error = ("\nPrevious attempt failed for xs="+io.compact(xs)+": "+
                         result.get("error","return only concise data, no prose")+
                         ". Revise the experiment. Previous source:\n"+relay.clip(source,1300))
                break
            rows.append(dict(xs=xs,measured=result["value"]))
        receipt = put("contrast-series",dict(design=design_ref,source=source_ref,measurements=refs,
                      complete=not error,rows=rows),design_ref,source_ref,*refs)
        if error:
            continue
        packet = ("\nSeparate runs of one provisional experiment, not a proof. From the original "
                  "order, check that these inputs and operations model the question. "
                  "Do not treat variable names as evidence. Distinguish values that change "
                  "from conclusions that hold generally. If generalizing, justify it from "
                  "the original constraints.\nIntended inputs: "+plan["inputs"]+
                  "\nProgram (may be wrong):\n"+relay.clip(source,2600)+
                  "\nActual input and output pairs: "+io.compact(rows))
        return receipt,packet
    return None,""


def develop(cell,order,drafts,prepare,integrate,observe,put,infer,prompt):
    ref,packet=measure(order,cell,put,infer,observe,prompt)
    task = "\nWrite a self-contained answer using the original evidence. Aim for 120-180 words."
    for _ in range(2):
        item=drafts[drafts[-1]["selected"]-1]
        if ref or item["screen"]["verdict"]!="Pass":
            if not fits(cell,[WRITE],1):
                return "reserve"
            step=put("production",dict(receipt=ref,packet=version(packet),
                     remaining=session.allowance(cell)),*([ref] if ref else []))
            try:
                text=prepare("compose",task+packet,independent=True)
                item=integrate(text,"compose",parent=step)
            except Halt as exc:
                if str(exc)!="unusable draft":
                    raise
                return "empty product"
        if not fits(cell,[REVIEW,WRITE],1):
            return "reserve"
        active=drafts[drafts[-1]["selected"]-1]
        if active["screen"]["verdict"]!="Pass":
            task+="\nCorrect this format error: "+io.compact(active["screen"]["errors"])
            continue
        check=("Check this product against the original request and supplied data. "
               "Critically verify the reasoning as well as any experiment. "
               "If a concrete issue remains, name it and how to fix it. Otherwise "
               "keep the product. At most 80 words.\nOrder: "+io.compact(order)+packet+
               "\nProduct: "+relay.clip(active["text"],2900))
        check=revision.ask(infer,"finish-check",check.replace("<|","< |"),
               dict(issue=revision.TEXT,decision=dict(type="string",enum=["keep","revise"])),REVIEW)
        step=put("finish-review",dict(review=check,version=active["number"]),active["candidate"])
        if not check or check["decision"]=="keep":
            return "retain" if check else "unresolved choice"
        if not fits(cell,[WRITE],1):
            return "reserve"
        try:
            proposal=prepare("amend-product",packet+"\nCheck this provisional criticism and "
                  "return the complete answer, preserving correct parts. "+check["issue"])
            integrate(proposal,"amend-product",parent=step)
        except Halt as exc:
            if str(exc)!="unusable draft":
                raise
            return "empty product"
        return "revision"
    return "format limit"
