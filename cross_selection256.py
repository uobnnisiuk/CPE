"""Screen one extension of a local commission. Select only on public matches."""
from pathlib import Path
import sys
from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import branching,construct,instruments,reframe,workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e247")


def compare(folder,fixed=None):
    rows = {}
    for key,b in (("q1","a"),("q2","b"),("q2","a")):
        mode = "basereclaim"+b
        order,book,calls = receipts(ROOT,mode,key)
        raw = read(Path("examples/e247")/(key+".json"))
        source,step,next_draft = book["attempts"][:3]
        active = book["attempts"][step["selected"]-1]
        require(decode(raw)==order and [d["calls"] for d in (source,step,next_draft)]==[1,2,3]
                and not step["added"] and calls[2]["maximum"]==1600,"different opportunity")
        task = construct.frontier(order,active)
        name,_,(provider,) = task
        require(task[0]==step["plan"]["target"]==next_draft["plan"]["target"] and
                provider in construct.frontier(order,source)[2] and
                source["sources"][provider]==active["sources"][provider] and
                not reframe.insufficiency(order,provider,name),"eligibility")
        msg = calls[2]["message"]
        require(msg["start"]=="def "+name+"(xs):\n","unexpected request")
        head = msg["start"]+"    shared_value = "+provider+"(xs)\n"
        msg = dict(msg,start=head,text=msg["text"]+"\nThe first assignment already obtains "+
                   provider+"(xs) as shared_value. Use this value directly. Complete "
                   "only the remaining indented body. Do not repeat the header.")
        def assemble(reply):
            return content(workshop.combine(active,name,content(head+reply,order)),order)
        label = key+b
        old = None if fixed is None else fixed[label]
        if fixed is not None:
            require(old and old["trial"]["events"],"unrecorded inference")
        start = cpu()
        record = trial(raw,label,(msg,calls[2]["seed"]),old and old["trial"],maximum=1600,
                       arm="baseunit",record_unusable=True,assemble=assemble)
        duration = old["cpu_ns"] if old else cpu()-start
        base = next_draft["trace"]["passed"]
        matched = branching.trace(order,record["public"])["passed"]
        data = dict(trial=record,cpu_ns=duration,active=active["number"],message=version(msg),
                    supply=provider,consumer=name,before=active["trace"]["passed"],
                    ordinary=base,actual=matched,win=set(matched)>set(base),
                    loss=len(base)==8 and matched!=base)
        if not old:
            save_new(folder/label,encode(data))
            print(label,data["ordinary"],data["actual"],flush=True)
        rows[label] = data
    keep = any(d["win"] for d in rows.values()) and not any(d["loss"] for d in rows.values())
    rows["keep"] = keep
    require(fixed is None or encode(rows)==encode(fixed),"replay mismatch")
    return rows


def assess(rows,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    bank = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    scores = {}
    for label,data in rows.items():
        if label=="keep":
            continue
        key,b = label[:2],label[-1]
        order,book,_ = receipts(ROOT,"basereclaim"+b,key)
        cases = decode(bank[key+".exam.json"])
        def count(text):
            hits = outcomes(order,text,cases)
            return None if hits is None else len(hits)
        scores[label] = dict(ordinary=count(book["attempts"][2]["text"]),
                             actual=count(data["trial"]["product"]))
    return scores


if __name__=="__main__":
    action,name,*rest = sys.argv[1:]
    path = Path(name)
    if action=="run":
        path.mkdir(mode=0o700)
        save_new(path/"selection.json",encode(compare(path)))
    else:
        require(action in ("check","assess"),"action")
        rows = compare(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(rows if action=="check" else assess(rows,Path(rest[0]))))
