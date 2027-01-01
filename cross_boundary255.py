"""Post-seal matched-slot diagnostics. No response selection or dispatch."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import folding,reframe
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts

ROOT = Path("records/e255")


def run(folder,stored=None):
    rows = {}
    for key in ("q1","q2"):
        raw = read(Path("examples/e255")/(key+".json"))
        order,book,calls = receipts(ROOT,"basepairworka",key)
        _,local,lc = receipts(ROOT,"baseunita",key)
        _,_,ac = receipts(ROOT,"basealonea",key)
        source = book["attempts"][1]
        facts = reframe.shared_case(order,source)
        require(order==decode(raw) and source["text"]==local["attempts"][1]["text"]
                and all(c[2]["seed"]==73 and c[2]["maximum"]==1600 for c in (calls,lc,ac))
                and facts,"comparison")
        msg = reframe.reconsider(order,facts,"pairwork")
        require(msg==calls[2]["message"],"paired request")
        plain,sep,tail = msg["text"].partition("\nTwo public observations on the same input")
        _,ask,rest = tail.partition("\nDerive both outputs from the requirements.")
        require(sep and ask and rest,"missing boundary")
        variants = dict(module=reframe.reconsider(order,facts,"regroup"),
                        question=dict(msg,text=plain+ask+rest),plain=dict(msg,text=plain))
        for kind in (variants if key=="q1" else reversed(variants)):
            label = key+"-"+kind
            def assemble(response):
                if kind!="module":
                    response = folding.project(order,msg["start"]+response)
                return content(response,order)
            prior = None if stored is None else stored[label]
            if stored is not None:
                require(prior and prior["trial"]["events"],"missing events")
            start = cpu()
            data = trial(raw,label,(variants[kind],73),prior and prior["trial"],maximum=1600,
                         arm="baseunit",record_unusable=True,assemble=assemble)
            row = dict(source=version(source["text"]),request=version(variants[kind]),trial=data,
                       cpu_ns=prior["cpu_ns"] if prior else cpu()-start)
            if not prior:
                save_new(folder/label,encode(row))
                print(label,flush=True)
            rows[label] = row
    require(stored is None or encode(rows)==encode(stored),"changed trial")
    return rows


def assess(rows,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    bank = snapshot(exam,decode(read(ROOT/"results.json"))["criteria"])
    result = {}
    for key in ("q1","q2"):
        order = decode(read(Path("examples/e255")/(key+".json")))
        cases = decode(bank[key+".exam.json"])
        products = {k:v["trial"]["product"] for k,v in rows.items() if k.startswith(key+"-")}
        for arm in ("unit","alone","pairwork"):
            _,book,_ = receipts(ROOT,"base"+arm+"a",key)
            draft = book["attempts"][2]
            require(draft["calls"]==3,"slot")
            products[key+"-"+arm] = draft["text"]
        for label,src in products.items():
            matches = outcomes(order,src,cases)
            result[label] = None if matches is None else len(matches)
    return result


if __name__=="__main__":
    action,name,*args = sys.argv[1:]
    p = Path(name)
    if action=="run":
        p.mkdir(mode=0o700)
        save_new(p/"contrast.json",encode(run(p)))
    else:
        require(action in ("check","assess"),"action")
        rows = run(p.parent,decode(read(p)))
        sys.stdout.buffer.write(encode(rows if action=="check" else assess(rows,Path(args[0]))))
