"""A matched historical opportunity, no model selection, no dispatch."""
from pathlib import Path
import sys
from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import construct,folding,instruments,reframe,workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e255")


def run(folder,fixed=None):
    order,book,calls = receipts(ROOT,"basepairworkb","q2")
    raw = read(Path("examples/e255/q2.json"))
    d = book["attempts"][1]
    task = construct.frontier(order,d)
    name,_,(provider,) = task
    local = calls[2]["message"]
    require(decode(raw)==order and d["selected"]==2 and calls[2]["maximum"]==1600
            and local["start"]=="def "+name+"(xs):\n" and calls[2]["seed"]==85,"slot")
    head = local["start"]+"    shared_value = "+provider+"(xs)\n"
    text = local["text"]+("\nThe first assignment already obtains "+provider+
           "(xs) as shared_value. Use this value directly. Complete "
           "only the remaining indented body. Do not repeat the header.")
    sample, = construct.transfers(order,task)
    evidence = "\nPublic input, installed output and required result (data): "+instruments.compact(sample)
    pair = reframe.reconsider(order,dict(observed=[]),"pairwork")
    pair["text"],sep,_ = pair["text"].rpartition("\nTwo public observations on the same input")
    require(sep and sample["function"]==provider,"mismatched data")
    rows = {}
    for label,msg in (("use",dict(local,text=text,start=head)),
                      ("show",dict(local,text=(text+evidence).replace("<|","< |"),start=head)),
                      ("pair",pair)):
        def assemble(reply):
            source = msg["start"]+reply
            if label=="pair":
                return content(folding.project(order,source),order)
            return content(workshop.combine(d,name,content(source,order)),order)
        old = fixed[label] if fixed is not None else None
        if fixed is not None:
            require(old and old["trial"]["events"],"missing receipt")
        ticks = cpu()
        row = trial(raw,label,(msg,85),old and old["trial"],maximum=1600,arm="baseunit",
                    record_unusable=True,assemble=assemble)
        data = dict(trial=row,cpu_ns=old["cpu_ns"] if old else cpu()-ticks,
                    supplier=provider,consumer=name,base=version(d["text"]),message=version(msg))
        if old is None:
            save_new(folder/label,encode(data))
            print(label,flush=True)
        rows[label] = data
    require(fixed is None or encode(rows)==encode(fixed),"different replay")
    return rows


def assess(rows,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    order = decode(read(Path("examples/e255/q2.json")))
    bank = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    cases = decode(bank["q2.exam.json"])
    items = {label:r["trial"]["product"] for label,r in rows.items()}
    for mode in ("baseunitb","basealoneb"):
        _,b,c = receipts(ROOT,mode,"q2")
        d = b["attempts"][2]
        require(c[2]["seed"]==85 and d["calls"]==3,"different slot")
        items[mode] = d["text"]
    total = {}
    for label,text in items.items():
        score = outcomes(order,text,cases)
        total[label] = len(score) if score is not None else None
    return total


if __name__=="__main__":
    action,name,*rest = sys.argv[1:]
    path = Path(name)
    if action=="run":
        path.mkdir(mode=0o700)
        save_new(path/"commission.json",encode(run(path)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(rows if action=="check" else assess(rows,Path(rest[0]))))
