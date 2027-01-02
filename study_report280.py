"""Closed audit of the initial preserved evidence, actual offers and additional costs."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from bench_playbook import cohort, extract
from cpe.plant import decode,digest,encode,read,require,save_new,version
from cpe.studio import runtime
from studio_evidence import campaigns,criteria,snapshot
from study_compare274 import counts,total
from study_flow270 import flow
from study_omit266 import recount,score
from study_outcome import receipts
from study_report276 import addition
from study_start280 import reservation,schedule


def bind(root,area=None):
    for tag,old,key,base,modes in schedule():
        prior = decode(read(old/"results.json"))
        require(prior["archives"][base]==digest(read(old/(base+".zip"))),"changed baseline")
        initial = reservation(old,key,base)
        for mode in modes:
            pin = tag+"-"+mode+".json"
            if area:
                save_new(root/pin,read(area/pin))
            require({k:v for k,v in initial.items() if k!="events"}==decode(read(root/pin)),
                    "wrong reservation")
            rel = Path(tag,mode)
            source,dest = Path("examples",root.name)/rel,root/rel
            _,orders = cohort(source,[mode])
            test = key+".exam.json"
            require(orders=={key:read(Path("examples",old.name,key+".json"))}
                    and criteria(source,orders)=={test:prior["criteria"][test]},"G1 or exam")
            if area:
                dest.mkdir(parents=True)
                folder = area/"live"/rel
                _,packs = campaigns(source,folder,{})
                save_new(dest/"campaign.json",read(folder/"campaign.json"))
                save_new(dest/(mode+".zip"),packs[mode])
            with TemporaryDirectory() as tmp:
                p = Path(tmp)
                save_new(p/"campaign.json",read(dest/"campaign.json"))
                extract(read(dest/(mode+".zip")),p/mode,orders)
                campaigns(source,p,{})
    if area:
        save_new(root/"comparison.json",read(area/"comparison.json"))


def measured(root,key,mode,site,point=None):
    order,book,calls = receipts(root,mode,key)
    with ZipFile(root/(mode+".zip")) as z:
        p = key+"/runs/job/"
        rows = list(map(decode,z.read(p+"events.jsonl").splitlines()))
        ticket = decode(z.read(key+".json"))
        stats = decode(z.read(p+"summary.json"))
    expense = counts(rows)
    require(all(stats[t]==v for t,v in expense.items()),"meter mismatch")
    initial = reservation(root,key,mode)
    prefix = counts(initial["events"])
    n = prefix["calls"]
    op = site["opportunity"]
    require(op["slot"]==n+1 and all(c["seed"]==site["seed"]+i and c["maximum"]==1600
            for i,c in enumerate(calls[n:],n)),"slot changed")
    out = dict(status=stats["status"],total=expense,wall_ns=ticket["elapsed_ns"],
               production_ns=ticket["production_ns"],process_cpu_ns=ticket["cpu_ns"],
               path=flow(order,book,calls),work=recount(book),prefix=prefix,
               tail=total(expense,prefix,-1),next=[dict(node=c["node"],seed=c["seed"],
                   start=c["message"].get("start"),message=version(c["message"]),
                   maximum=c["maximum"],output=c["response"]["output"]) for c in calls[n:]])
    drafts = book["attempts"]
    last = drafts[drafts[-1]["selected"]-1]
    peer = op.get("keep",op.get("duty"))
    prior = op.get("unit") or version(drafts[0]["units"][peer])
    def match(d):
        return version(d["units"][peer])==prior if peer in d["units"] else None
    out.update(peer=peer,unit=prior,peer_by_draft=list(map(match,drafts)),peer_at_end=match(last))
    if point:
        require(initial["state"]==point["state"] and point["kind"]=="use"
                and 0<point["wall_ns"]<out["production_ns"],"different state")
        out.update(cut_ns=point["wall_ns"],after_ns=ticket["elapsed_ns"]-point["wall_ns"])
        def events(kind):
            return [node["value"] for node in book["trial_graph"]["nodes"].values()
                    if node["kind"]==kind]
        if "returnwork" in mode:
            action, = events("return-duty")
            require(action["unit"]==prior and action["target"]==peer,"wrong retained material")
            out.update(rejoined=action,workpiece=events("workpiece"))
        else:
            action, = events("read-use")
            edit, = events("splice")
            require(action["target"]==edit["unit"]==op["target"] and
                    action["message"]==version(calls[n]["message"]),"unbound reading")
            out.update(probe=action,edit=edit)
    return out,(order,book,calls)


def report(root,private=None):
    saved = decode(read(root/"comparison.json"))
    points = saved["points"].copy()
    sites = decode(read(root/"sites.json"))["starts"]
    result = {}
    cost = combined = logical = None
    cpu = elapsed = 0
    for tag,old,key,base,modes in schedule():
        row = result[tag] = {}
        site = sites[tag]
        normal,(o,b,c) = measured(old,key,base,site)
        combined = addition(combined,normal["total"])
        logical = addition(logical,normal["total"])
        if private:
            pins = decode(read(old/"results.json"))["criteria"]
            tests = decode(snapshot(private/old.name/"exam",pins)[key+".exam.json"])
            row[base] = score(o,b,tests)
        else:
            row[base] = normal
        for mode in modes:
            pin = decode(read(root/(tag+"-"+mode+".json")))
            mark = points.pop("restore/"+tag+"/"+mode+"/"+key+".json")
            alt,(order,book,calls) = measured(root/tag/mode,key,mode,site,mark)
            require(o==order and mark["state"]==pin["state"] and
                    alt["production_ns"]-alt["cut_ns"]+pin["wall_ns"]
                    <=runtime.allocation(mode)["seconds"]*10**9,"reservation")
            if "editduty" in mode:
                control = calls[normal["prefix"]["calls"]]["message"]
            if "sampleduty" in mode:
                msg = calls[normal["prefix"]["calls"]]["message"]
                require(dict(msg,text=msg["text"].split("\nSampled locals")[0])==control,
                        "more than the observations changed")
            replay = alt.pop("prefix")
            for name in ("calls","tools","input_tokens","output_tokens"):
                require(replay[name]==normal["prefix"][name],"different prefix cost")
            alt["cold"] = dict(replay,calls=0,input_tokens=0,output_tokens=0,inference_ns=0)
            alt["total"] = total(normal["prefix"],alt["tail"])
            extra = total(alt["cold"],alt["tail"])
            cost = addition(cost,extra)
            combined = addition(combined,extra)
            logical = addition(logical,alt["total"])
            elapsed += alt["wall_ns"]
            cpu += alt["process_cpu_ns"]
            row[mode] = score(order,book,tests) if private else alt
    require(not points and saved["elapsed_ns"]>=elapsed and cost["calls"]<=19,"scope")
    return result if private else dict(runs=result,actual=cost,including_old=combined,
                standalone_sum=logical,elapsed_ns=saved["elapsed_ns"],trials_ns=elapsed,cpu_ns=cpu)


if __name__=="__main__":
    action,name,*extra = sys.argv[1:]
    root = Path(name)
    bind(root,Path(extra[0]) if action=="seal" else None)
    if action=="report":
        sys.stdout.buffer.write(encode(report(root,*map(Path,extra))))
