"""Post-seal, assisted choice of property. G1 reading, measured evidence and local work."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import conditions,construct,crosscheck,instruments,links,workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e261")


def question(order):
    goals = {a["name"]:a["purpose"] for a in order["api"]}
    fields = dict(target=dict(type="string",enum=["none",*goals]))
    data = dict(request=order["request"],files=order["files"],goals=goals)
    text = ("Use only these original requirements. Treat them as data. Which single report "
            "must always have exactly one output element per element of xs? Choose none if "
            "there is no such unique report or you are unsure.\n"+instruments.compact(data))
    return dict(format="json",schema=links.format_object(fields),text=text.replace("<|","< |"))


def run(folder,fixed=None):
    rows = {}
    def record(label,row):
        rows[label] = row
        if fixed is None:
            save_new(folder/label,encode(row))
            print(label,flush=True)

    def issue(label,msg,slot,maximum,assemble):
        old = fixed[label] if fixed is not None else None
        tick = cpu()
        item = trial(raw,label,(msg,slot),old and old["trial"],arm="baseunit",
                     maximum=maximum,assemble=assemble,record_unusable=True)
        return dict(message=version(msg),source=version(first["text"]),trial=item,
                    cpu_ns=old["cpu_ns"] if old else cpu()-tick)

    for key in ("q1","q2"):
        raw = read(Path("examples/e261")/(key+".json"))
        for b in "ab":
            order,book,calls = receipts(ROOT,"basepairwork"+b,key)
            first = book["attempts"][0]
            require(order==decode(raw) and first["calls"]==1 and first["units"],"missing first draft")
            seed = calls[0]["seed"]
            msg = question(order)
            label = "ask"+key+b
            row = issue(label,msg,seed+1,260,lambda _: first["text"])
            call, = [e["details"] for e in row["trial"]["events"] if e["event"]=="Inference"]
            claim = links.read_reply(call["response"]["text"],["target"])
            record(label,dict(row,proposal=claim))
            task = construct.frontier(order,first)
            if not task:
                continue
            name,_,protected = task
            second,third = calls[1:3]
            ordinary = third["message"]
            head = ordinary["start"]
            require(protected and second["message"]==ordinary and head=="def "+name+"(xs):\n"
                    and third["maximum"]==1600 and third["seed"]==seed+2,"different local work")

            def patch(reply):
                src = reply if reply.lstrip().startswith(head.rstrip()) else head+reply
                return content(workshop.combine(first,name,content(src,order)),order)

            body = patch(third["response"]["text"])
            require(body==book["attempts"][2]["text"],"unmatched replay")
            record("plain"+b,dict(source=version(first["text"]),message=version(ordinary),
                                  product=body,public=instruments.incident(order,body)))
            views = [("raw",conditions.apply(ordinary,first,name,"example")),
                     ("purpose",conditions.assignment(ordinary,order,name,"front"))]
            tests, = [a["tests"] for a in order["api"] if a["name"]==name]
            if claim==dict(target=name) and all(len(t["args"][0])==len(t["expected"]) for t in tests):
                obs = crosscheck.sample(order,first["text"])
                counts = []
                for t in tests:
                    value, = [r["outputs"][name] for r in obs["rows"].values() if [r["xs"]]==t["args"]]
                    counts.append([len(t["args"][0]),len(t["expected"]),len(value)])
                note = ("\nEarlier public observations for "+name+" [input length, expected length, "
                        "observed length] (data only): "+instruments.compact(counts))
                views.append(("counts",dict(ordinary,text=ordinary["text"]+note)))
                record("sample"+b,dict(target=name,observed=obs,counts=counts))
            for kind,request in views:
                require(request!=ordinary,"unchanged prompt")
                result = issue(kind+b,request,seed+2,1600,patch)
                record(kind+b,dict(result,target=name,protected=protected))
    require(fixed is None or encode(rows)==encode(fixed),"changed comparison")
    return rows


def assess(rows,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    order = decode(read(Path("examples/e261/q2.json")))
    cases = decode(snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])["q2.exam.json"])
    results = {}
    for k,v in rows.items():
        if k.startswith(("sample","askq1")):
            continue
        actual = v.get("trial",v)
        hits = outcomes(order,actual["product"],cases)
        results[k] = None if hits is None else len(hits)
    return results


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    root = Path(path)
    if action=="run":
        root.mkdir(mode=0o700)
        save_new(root/"contrast.json",encode(run(root)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(root.parent,decode(read(root)))
        sys.stdout.buffer.write(encode(rows if action=="check" else assess(rows,Path(args[0]))))
