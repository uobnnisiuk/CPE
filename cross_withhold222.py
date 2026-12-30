"""Post-seal ablation. Select by a recorded public contradiction, before grading."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import Halt, decode, encode, read, require, save_new, version
from cpe.studio import branching, experience, workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts


def context(root, style):
    for block in "ab":
        mode = "base"+style+block
        o,book,calls = receipts(root,mode,"q1")
        if not book:
            continue
        nodes = book["trial_graph"]["nodes"].values()
        for node in nodes:
            if node["kind"]!="check-result" or node["value"]["outcome"]!="contradiction":
                continue
            check = node["value"]
            d = book["attempts"][check["base"]-1]
            name = check["target"]
            pos, = [i+1 for i,c in enumerate(calls) if c["node"]=="properties"]
            if pos>=len(calls) or calls[pos]["node"]!="retry":
                continue
            retry = calls[pos]
            msg = branching.instructions(o,plan=dict(route="local",target=name))
            msg["start"] = "def "+name+"(xs):\n"
            msg["text"] += "\nOnly the function body remains to be completed. No other definitions."
            if style=="informedtest":
                msg = experience.advise(experience.verification(o),msg)
            before,tail = msg["text"].rsplit("\n",1)
            full = retry["message"]
            require(full["text"].startswith(before+"\nA separate proposed reference failed") and
                    full["text"].endswith("\n"+tail) and dict(full,text=msg["text"])==msg and
                    retry["maximum"]==1600,"unexpected intervention")
            return mode,o,d,name,retry,msg


def collect(root, folder, archive=None):
    rows = {}
    for style in ("modeltest","informedtest"):
        selected = context(root,style)
        if not selected:
            continue
        mode,o,d,name,retry,msg = selected
        path = folder/mode
        head = msg["start"]
        def assemble(reply):
            body = reply if reply.lstrip().startswith(head.rstrip()) else head+reply
            return content(workshop.combine(d,name,content(body,o)),o)
        old = None
        if archive is not None or path.exists():
            old = archive[mode] if archive is not None else decode(read(path))
            require(type(old) is dict and type(old.get("without")) is dict,"missing call")
        try:
            original = assemble(retry["response"]["text"])
        except Halt as exc:
            require(str(exc)=="unusable draft","unexpected response")
            original = ""
        t = cpu()
        call = trial(encode(o),mode,(msg,retry["seed"]),old["without"] if old is not None else None,
                     maximum=1600,arm="baseunit",record_unusable=True,assemble=assemble)
        row = dict(mode=mode,base=version(d["text"]),target=name,seed=retry["seed"],
                   with_packet=original,without=call,cpu_ns=old["cpu_ns"] if old is not None else cpu()-t,
                   removed=retry["response"]["input"]-call["input"],same=original==call["product"])
        rows[mode] = row
        if old is None:
            save_new(path,encode(row))
    require(archive is None or encode(archive)==encode(rows),"ablation drift")
    return rows


def score(root, rows, exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    cases = decode(snapshot(exam,decode(read(root/"results.json"))["criteria"])["q1.exam.json"])
    scores = {}
    for mode,row in rows.items():
        o,book,_ = receipts(root,mode,"q1")
        group = scores[mode] = {}
        for label,source in (("with",row["with_packet"]),("without",row["without"]["product"])):
            if label=="with" and source:
                require(any(t["text"]==source for t in book["attempts"]),"unaligned proposal")
            hits = outcomes(o,source,cases) if source else None
            group[label] = dict(product=version(source), independent=None if hits is None else len(hits))
    return scores


if __name__=="__main__":
    action,root,destination,*extra = sys.argv[1:]
    root, dest = Path(root),Path(destination)
    if action=="run":
        dest.mkdir(exist_ok=True)
        save_new(dest/"pairs.json",encode(collect(root,dest)))
    else:
        archive = decode(read(dest))
        require(action in ("check","assess") and type(archive) is dict,"mode or archive")
        rows = collect(root,dest.parent,archive)
        if action=="assess":
            rows = score(root,rows,Path(extra[0]))
        sys.stdout.buffer.write(encode(rows))
