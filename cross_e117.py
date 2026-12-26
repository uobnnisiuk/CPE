"""Match each first measured writing call to a fresh unassisted production call.

The experiments are finished first. Only sealed public-order data and model
receipts enter replay. The anonymous panel and criteria never go to the model.
"""
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
import sys

from cpe.plant import decode, digest, encode, read, require, save_new, version
from cpe.studio.lineage import Lineage
from cpe.studio.workshop import brief
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import campaigns, criteria, label, opinions, snapshot
from study_workshop import ordered

CASES = {"reinvest":"e115", "pivot":"e117"}
RECORDS = Path("records/e117")


def first_measured(z, key, mode):
    raw=z.read(key+"/input.json")
    job=key+"/runs/job/"
    m=decode(z.read(job+"g3.json"))["material"]
    if not m:
        return
    graph=Lineage(**m["trial_graph"])
    graph.check()
    calls=[x["details"] for x in map(decode,z.read(job+"events.jsonl").splitlines())
           if x["event"]=="Inference"]
    if mode=="pivot":
        if len(m["attempts"])<2:
            return
        measured=next((n["value"]["result"] for n in ordered(graph) if n["kind"]=="measurement"),None)
        if not measured or not measured["ok"]:
            return
        draft=m["attempts"][1]
        require(draft["plan"]["route"]=="alternative","wrong pivot")
    else:
        links={version(n) for n in ordered(graph) if n["kind"]=="application"
               and n["value"]["appraisal"]}
        draft=next((t for t in m["attempts"] if
                    links.intersection(graph.get(t["candidate"])["parents"])),None)
        if draft is None:
            return
    observed=calls[draft["calls"]-1]
    require(observed["state"]=="ok" and observed["maximum"]==840 and
            observed["node"]==("alternative" if mode=="pivot" else "apply"),"bad slot")
    original=dict(format="text",text=brief(decode(raw)))
    require(calls[0]["message"]==original and observed["message"]["text"].startswith(original["text"]),
            "changed instructions")
    return raw,original,observed["seed"],draft


def gather(archives, saved=None):
    links, samples, orders = {},{},{}
    for mode,era in CASES.items():
        with ZipFile(BytesIO(archives[era])) as z:
            keys=sorted(p[:-5] for p in z.namelist() if "/" not in p and p.endswith(".json"))
            require(keys,"missing cohort")
            for key in keys:
                case=first_measured(z,key,mode)
                if not case:
                    continue
                raw,original,seed,draft=case
                require(orders.setdefault(key,raw)==raw,"order mismatch")
                name=key+"-"+str(seed)
                if name not in samples:
                    prior=saved["samples"][name] if saved is not None else None
                    samples[name]=trial(raw,name,(original,seed),prior)
                links.setdefault(key,{})[mode]=dict(seed=seed,step=draft["number"],
                        measured=digest(draft["text"].encode()),direct=name)
    return dict(comparisons=links,samples=samples),orders


def start(parent):
    archives={}
    orders=None
    for mode,era in CASES.items():
        files,blobs,_=campaigns(Path("examples")/era,parent/era/"live",{})
        require(orders is None or files==orders,"different tasks")
        archives[era]=blobs[mode]
        orders=files
    panel=parent/"e117"/"panel"
    panel.mkdir(mode=0o700)
    result,inputs=gather(archives)
    save_new(panel/"diagnostic.json",encode(result))
    require(gather(archives,result)[0]==result,"replay")
    # Join after the single-call controls are committed.
    pins=criteria(Path("examples/e117"),orders)
    docs=snapshot(parent/"e117"/"exam",pins)
    packets={}
    for era in CASES.values():
        for token,record in decode(read(parent/era/"blind.json")).items():
            require(packets.setdefault(token,record)==record,"label drift")
    for key,arms in result["comparisons"].items():
        for row in arms.values():
            raw=inputs[key]
            text=result["samples"][row["direct"]]["product"]
            token=label(key,raw,text,pins)
            case=dict(input=decode(raw),product=text,rubric=docs[key+".exam.md"].decode())
            require(packets.setdefault(token,case)==case,"bad identity")
    save_new(panel/"blind.json",encode(packets))
    print(len(result["samples"]),"diagnostics,",len(packets),"unique anonymous products")


def partition(parent, create):
    panel=parent/"e117"/"panel"
    display={}
    votes=opinions(panel/"exam",display=display)
    axes=[decode(read(panel/("axes-"+x+".json"))) for x in ("a","b")]
    require(all(v.keys()==display.keys() for v in axes),"incomplete opinions")
    for era in CASES.values():
        dest=parent/era
        subset=decode(read(dest/"blind.json"))
        require(all(display[k]==row for k,row in subset.items()),"different packet")
        for prefix,items in (("review",votes),("axes",axes)):
            for tag,batch in zip(("a","b"),items,strict=True):
                path=dest/(prefix+"-"+tag+".json")
                content=encode({k:batch[k] for k in subset})
                if create:
                    save_new(path,content)
                require(read(path)==content,"votes drift")
    return display,votes


def check(parent=None, publish=False):
    archives,inputs={},{}
    panel=parent/"e117"/"panel" if parent else None
    if publish:
        save_new(RECORDS/"diagnostic.json",read(panel/"diagnostic.json"))
    results=decode(read(RECORDS/"diagnostic.json"))
    for mode,era in CASES.items():
        root=Path("records")/era
        archives[era]=read(root/(mode+".zip"))
        inputs[mode]=decode(read(root/"results.json"))
        require(inputs[mode]["archives"][mode]==digest(archives[era]),"archive drift")
    data,orders=gather(archives,results)
    require(data==results,"diagnostic drift")
    if parent is None:
        return
    display,votes=partition(parent,False)
    pins=inputs["pivot"]["criteria"]
    require(pins==inputs["reinvest"]["criteria"],"criteria differ")
    docs=snapshot(parent/"e117"/"exam",pins)
    keys=set().union(*(decode(read(parent/e/"blind.json")).keys() for e in CASES.values()))
    pairs={}
    for key,modes in results["comparisons"].items():
        raw=orders[key]
        for mode,case in modes.items():
            grade=inputs[mode]["arms"][mode][key]["grades"]["trial"+str(case["step"])]
            require(grade["product"]==case["measured"],"different draft")
            text=results["samples"][case["direct"]]["product"]
            token=label(key,raw,text,pins)
            keys.add(token)
            require(display[token]==dict(input=decode(raw),product=text,
                       rubric=docs[key+".exam.md"].decode()),"diagnostic identity")
            technical=evaluate(decode(raw),text,None)["verdict"]=="Review"
            yes=[batch[token]["accept"] for batch in votes]
            pairs.setdefault(key,{})[mode]=dict(direct=technical and all(yes),
                    direct_technical=technical,direct_votes=yes,measured=grade["passed"],**{
                    k:case[k] for k in ("seed","step")})
    require(display.keys()==keys,"out-of-scope work")
    summary=encode(dict(pairs=pairs,anonymous=len(keys),votes=list(map(version,votes))))
    path=RECORDS/"diagnostic-votes.json"
    if publish:
        save_new(path,summary)
    require(read(path)==summary,"vote drift")


if __name__=="__main__":
    command=sys.argv[1]
    parent=Path(sys.argv[2]) if len(sys.argv)==3 else None
    if command=="produce":
        start(parent)
    elif command=="partition":
        partition(parent,True)
    elif command in ("check","publish"):
        check(parent,command=="publish")
        print("Verified E117 diagnostic responses")
    else:
        raise SystemExit("unknown action")
