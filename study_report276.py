"""Recompute continuation identities and cost splits from sealed production only."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from bench_playbook import cohort, extract
from cpe.plant import decode,digest,encode,read,require,save_new
from cpe.studio import branching,reframe,runtime,workshop
from studio_evidence import campaigns,criteria,snapshot
from study_compare274 import counts,reason,total,trace
from study_flow270 import flow
from study_omit266 import recount,score
from study_outcome import receipts
from study_start276 import ARMS,BASE,KNOWN,CONTRASTS,VIEWS,assembled,opening
from study_use272 import use


def historical(root,area=None):
    """Existing campaign replay and version checks apply to each new path."""
    view = root.name=="e278"
    for era,key in (CONTRASTS if view else KNOWN).items():
        base = Path("records",era)
        require(digest(read(base/(BASE+".zip")))==decode(read(base/"results.json"))["archives"][BASE],
                "different reference run")
        initial = (assembled if view else opening)(base,BASE,key)
        fixed = {k:v for k,v in initial.items() if k!="events"}
        if area:
            save_new(root/(era+".json"),read(area/(era+".json")))
        require(fixed==decode(read(root/(era+".json"))),"changed reservation")
        for mode in (VIEWS if view else ARMS):
            rel = Path(era,mode)
            source = Path("examples",root.name)/rel
            dest = root/rel
            _,orders = cohort(source,[mode])
            require(orders=={key:read(Path("examples",era,key+".json"))},"different G1")
            if area:
                dest.mkdir(parents=True)
                folder = area/"live"/rel
                _,packs = campaigns(source,folder,{})
                save_new(dest/"campaign.json",read(folder/"campaign.json"))
                save_new(dest/(mode+".zip"),packs[mode])
            with TemporaryDirectory() as tmp:
                path = Path(tmp)
                save_new(path/"campaign.json",read(dest/"campaign.json"))
                extract(read(dest/(mode+".zip")),path/mode,orders)
                campaigns(source,path,{})
    if area:
        save_new(root/"comparison.json",read(area/"comparison.json"))


def measured(root,mode,k,point=None,*,view=False):
    o,book,calls = receipts(root,mode,k)
    with ZipFile(root/(mode+".zip")) as z:
        p = k+"/runs/job/"
        rows = list(map(decode,z.read(p+"events.jsonl").splitlines()))
        ticket = decode(z.read(k+".json"))
        stats = decode(z.read(p+"summary.json"))
    expense = counts(rows)
    require(all(stats[t]==v for t,v in expense.items()),"ledger")
    early = (assembled if view else opening)(root,mode,k) if book else None
    opportunity = (early["kind"] if early else "material" if
                    reason(o,book["attempts"] if book else [],calls)=="paired" else None)
    out = dict(status=stats["status"],total=expense,wall_ns=ticket["elapsed_ns"],
               production_ns=ticket["production_ns"],process_cpu_ns=ticket["cpu_ns"],
               path=flow(o,book,calls) if book else None,
               work=recount(book) if book else None,opportunity=opportunity)
    if opportunity=="duties":
        if point:
            require(point["state"]==early["state"],"different duties or remaining budget")
        third = calls[2]
        require(third["seed"]==73 and third["maximum"]==(900 if mode==BASE else 1600)
                and third["node"]==("piece" if mode==BASE else "draft"),"different activity")
        if mode in ARMS:
            msg = (reframe.reconsider(o,dict(observed=[]),"concise") if mode==ARMS[0] else
                   dict(format="python",text=branching.stable_request(
                       o,"wholeduty",workshop.brief(o)).replace("<|","< |")))
            require(third["message"]==msg,"not the G1-only request")
        out["prefix"] = counts(early["events"])
        out["reason"] = "initial duties"
    elif opportunity=="view":
        from cpe.studio import shape
        if point:
            require(point["state"]==early["state"],"different assembly or budget")
        out["prefix"] = counts(early["events"])
        n = out["prefix"]["calls"]
        first = book["attempts"][0]
        proof,msgs = shape.representation(o,first)
        out["distinction"] = proof
        out["reason"] = "same observed value, distinct requirements"
        call = calls[n]
        require(call["seed"]==runtime.OPERATING[mode][2]+n and call["maximum"]==1600,
                "different next slot")
        if mode in VIEWS:
            require(call["node"]=="retry" and call["message"]==msgs[runtime.OPERATING[mode][1]],
                    "different evidence or commission")
        for d in book["attempts"][1:]:
            if d["calls"]!=n+1 or not d["units"]:
                continue
            peer,name = proof["keep"],proof["target"]
            out["peer_preserved"] = d["units"].get(peer)==first["units"][peer]
            if mode in VIEWS:
                require(out["peer_preserved"],"different peer")
            if mode==VIEWS[0]:
                before = first["units"][name]
                after = d["units"][name]
                line = "    xs = part_1(xs)\n"
                require(d["plan"]["route"]=="handoff" and line in after and
                        after.replace(line,"",1)==before,"different consumer")
                out["consumer_preserved"] = True
            break
    elif opportunity=="material":
        out["prefix"] = trace(root,mode,k,point)[0]["prefix"]
        del out["prefix"]["wall_ns"]
        out["reason"] = "recovered workpiece"
    else:
        out["reason"] = reason(o,book["attempts"] if book else [],calls)
    if opportunity:
        out["tail"] = total(expense,out["prefix"],-1)
        out["next"] = [dict(node=c["node"],seed=c["seed"],maximum=c["maximum"],
                          output=c["response"]["output"]) for c in calls[out["prefix"]["calls"]:]]
        if point:
            require(point["kind"]==opportunity and 0<point["wall_ns"]<out["production_ns"],"cut")
            out["cut_ns"] = point["wall_ns"]
            out["after_ns"] = ticket["elapsed_ns"]-point["wall_ns"]
    return out,(o,book,calls)


def addition(a,b):
    return total(a,b) if a else b


def report(root,private=None):
    old = root.name in ("e276","e278")
    view = root.name in ("e278","e279")
    saved = decode(read(root/"comparison.json"))
    points = saved["points"].copy()
    runs = {}
    cost,logical,combined = None,None,None
    elapsed = cpu = 0
    if not old:
        src = Path("examples",root.name)
        _,orders = cohort(src,[BASE])
        branches = set()
    for era,k in ((CONTRASTS if view else KNOWN).items() if old else ((root.name,k) for k in orders)):
        where = Path("records",era) if old else root
        point = None if old else points.pop("points/"+k+".json")
        base,(o,book,calls) = measured(where,BASE,k,point,view=view)
        if old:
            require(base["opportunity"]==("view" if view else "duties"),"changed eligibility")
            pin = decode(read(root/(era+".json")))
            active = VIEWS if view else ARMS
        else:
            require(bool(point)==bool(base["opportunity"]),"reservation coverage")
            pin = point
            active = ([{"view":VIEWS[0],"duties":ARMS[0],"material":"baseanchora"}[point["kind"]]] if point else [])
            if active:
                branches.add(k)
            cost = addition(cost,base["total"])
            cpu += base["process_cpu_ns"]
            elapsed += base["wall_ns"]
        logical = addition(logical,base["total"])
        combined = addition(combined,base["total"])
        output = runs[era if old else k] = {BASE:base}
        if private:
            source = Path("examples",era)
            _,exam_orders = cohort(source,decode(read(source/"manifest.json"))["modes"])
            pins = criteria(source,exam_orders)
            require(pins==decode(read(where/"results.json"))["criteria"],"different exam")
            tests = decode(snapshot(private/era/"exam",pins)[k+".exam.json"])
            output[BASE] = score(o,book,tests) if book else None
        for mode in active:
            rel = Path(era,mode) if old else Path("forks",k)
            mark = points.pop("restore/"+str(rel if old else k)+"/"+k+".json")
            if not old:
                _,part = cohort(src/rel,[mode])
                require(part=={k:orders[k]} and criteria(src/rel,part)[k+".exam.json"]==
                        criteria(src,orders)[k+".exam.json"],"different order or acceptance")
            alt,(a,m,second) = measured(root/rel,mode,k,mark,view=view)
            require(o==a and mark["state"]==pin["state"] and mark["kind"]==pin["kind"]
                    and alt["production_ns"]-alt["cut_ns"]+pin["wall_ns"]
                    <=runtime.allocation(mode)["seconds"]*10**9,"different reservation")
            if mode=="baseanchora":
                match = use(o,book,calls,m,second)
                require(match["source"]["matched"],"workpiece")
                alt["transition"] = match
            replay = alt.pop("prefix")
            for key in ("calls","tools","input_tokens","output_tokens"):
                require(replay[key]==base["prefix"][key],"wrong playback")
            alt["cold"] = dict(replay,calls=0,input_tokens=0,output_tokens=0,inference_ns=0)
            alt["total"] = total(base["prefix"],alt["tail"])
            alt["standalone_ns"] = None if old else base["cut_ns"]+alt["after_ns"]
            extra = total(alt["cold"],alt["tail"])
            cost = addition(cost,extra)
            combined = addition(combined,extra)
            logical = addition(logical,alt["total"])
            elapsed += alt["wall_ns"]
            cpu += alt["process_cpu_ns"]
            output[mode] = score(a,m,tests) if private else alt
    require(not points and saved["elapsed_ns"]>=elapsed,"unexpected points or clock")
    if not old:
        for top in (src,root):
            require({p.name for p in (top/"forks").glob("*")}==branches,"branch scope")
    return runs if private else dict(runs=runs,actual=cost,including_old=combined,
                standalone_sum=logical,elapsed_ns=saved["elapsed_ns"],trials_ns=elapsed,cpu_ns=cpu)


if __name__=="__main__":
    action,name,*extra = sys.argv[1:]
    root = Path(name)
    if root.name in ("e276","e278"):
        historical(root,Path(extra[0]) if action=="seal" else None)
    if action=="report":
        sys.stdout.buffer.write(encode(report(root,*map(Path,extra))))
