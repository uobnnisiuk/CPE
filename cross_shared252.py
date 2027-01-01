"""Same first job and same next slot on known orders. Never submit a candidate."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import folding,instruments,reframe
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e251")


def run(folder,closed=None):
    rows = {}
    for b in "ab":
        o,book,prior = receipts(ROOT,"basereclaim"+b,"q1")
        raw = read(Path("examples/e251/q1.json"))
        source = book["attempts"][0]
        facts = reframe.shared_case(o,source)
        require(facts and o==decode(raw) and source["calls"]==1,"missing opportunity")
        for style in (("regroup","pairwork") if b=="a" else ("pairwork","regroup")):
            label = style+"-"+b
            path = folder/label
            msg = reframe.reconsider(o,facts,style)
            def assemble(reply):
                if style=="pairwork":
                    reply = folding.project(o,msg["start"]+reply)
                return content(reply,o)
            stored = (closed[label] if closed is not None else
                      decode(read(path)) if path.exists() else None)
            if closed is not None or path.exists():
                require(stored and stored["trial"]["events"],"missing inference")
            start = cpu()
            record = trial(raw,label,(msg,prior[0]["seed"]+1),
                           stored and stored["trial"],maximum=1600,arm="baseunit",
                           record_unusable=True,assemble=assemble)
            row = dict(g1=version(o),source=version(source["text"]),facts=facts,
                       cpu_ns=stored["cpu_ns"] if stored else cpu()-start,trial=record)
            if not stored:
                save_new(path,encode(row))
                print(label,flush=True)
            rows[label] = row
    require(closed is None or encode(rows)==encode(closed),"changed inference")
    return rows


def assess(data,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    cases = decode(snapshot(private/"e251"/"exam",decode(read(ROOT/"results.json"))["criteria"])["q1.exam.json"])
    rows = {}
    for b in "ab":
        o,d,c = receipts(ROOT,"basereclaim"+b,"q1")
        _,alone,ac = receipts(ROOT,"basealone"+b,"q1")
        require(d["first"]==alone["first"] and c[1]["seed"]==ac[1]["seed"],"unpaired")
        sources = dict(first=d["first"],local=d["attempts"][1]["text"],
                       independent=alone["attempts"][1]["text"])
        for style in ("regroup","pairwork"):
            sources[style] = data[style+"-"+b]["trial"]["product"]
        scored = {}
        for name,text in sources.items():
            good = outcomes(o,text,cases)
            scored[name] = None if good is None else len(good)
        rows[b] = scored
    return rows


if __name__=="__main__":
    action,name,*args = sys.argv[1:]
    path = Path(name)
    if action=="run":
        path.mkdir(mode=0o700,exist_ok=True)
        require(not (path/"shared.json").exists(),"sealed")
        save_new(path/"shared.json",encode(run(path)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(path.parent,decode(read(path)))
        sys.stdout.buffer.write(encode(rows if action=="check" else assess(rows,Path(args[0]))))
