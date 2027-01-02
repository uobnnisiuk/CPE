"""One normal campaign. Compare only at a predeclared opportunity, before any grade."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns

from bench_playbook import cohort
from cpe.plant import decode,encode,read,require,save_new
from cpe.studio import interventions,runtime
from studio_evidence import campaigns,criteria,snapshot
from study_compare274 import report as material_report,total
from study_fork274 import campaign
from study_omit266 import score
from study_outcome import receipts
from study_report280 import measured
from study_sites280 import inspect
from study_start280 import reservation

SOURCE = Path("examples/e281")
BASE = "baseretunea"
KEY = "q1"


def opportunity(root):
    # Only the public history through the first draft (or its immediate recovery).
    # The later recorded offer in the census is deliberately excluded.
    order,book,_ = receipts(root,BASE,KEY)
    if not book or not book["attempts"]:
        return "no draft",None,None
    site = inspect(root,KEY,BASE,71,{})
    why = site["reason"]
    op = site["opportunity"]
    if why=="observed local mismatch":
        if not interventions.occasion(order,book["attempts"][0],op["target"]):
            return "outside edit scope",None,None
        mode = "basesampledutya"
    elif why in ("possible return to direct","possible return to reclaim"):
        mode = "basereturnworka"
    else:
        return why,None,None
    pin = reservation(root,KEY,BASE)
    left = pin["state"]["remaining"]
    n = left["calls"]
    if not (n>=1 and left["tools"]>=n+2 and left["output"]>=n*1600 and
            left["tokens"]>=8192*n and (mode!="basereturnworka" or n==1)):
        return "insufficient continuation",None,None
    return why,mode,pin


def run(area):
    start = monotonic_ns()
    marks = campaign(SOURCE,area/"live",area/"points",BASE)
    if marks:
        why,mode,state = "paired","baseanchora",marks[KEY]
    else:
        with TemporaryDirectory() as temp:
            root = Path(temp)/SOURCE.name
            root.mkdir()
            _,packs = campaigns(SOURCE,area/"live",{})
            save_new(root/(BASE+".zip"),packs[BASE])
            why,mode,state = opportunity(root)
    assignment = dict(reason=why,mode=mode,cut=state and {k:v for k,v in state.items() if k!="events"})
    save_new(area/"assignment.json",encode(assignment))
    if mode:
        src = SOURCE/"offers"/mode/KEY
        _,subset = cohort(src,[mode])
        require(subset=={KEY:read(SOURCE/(KEY+".json"))} and
                criteria(src,subset)==criteria(SOURCE,subset),"changed assignment")
        campaign(src,area/"forks"/KEY,area/"restore"/KEY,mode,state,duties="use" if not marks else False)
    save_new(area/"comparison.json",encode(dict(elapsed_ns=monotonic_ns()-start,
        assignment=assignment,keys=[KEY] if mode else [],
        points={str(p.relative_to(area)):decode(read(p)) for f in ("points","restore")
                for p in (area/f).rglob("*.json")})))


def report(root,exam=None):
    saved = decode(read(root/"comparison.json"))
    p = saved["points"]["points/q1.json"]
    why,mode,pin = ("paired","baseanchora",p) if p else opportunity(root)
    require(saved["assignment"]==dict(reason=why,mode=mode,
            cut=pin and {k:v for k,v in pin.items() if k!="events"}),"assignment")
    if p or not mode:
        return material_report(root,exam)
    rel = Path("forks",KEY)
    dest = root/rel
    _,orders = cohort(SOURCE,[BASE])
    _,part = cohort(SOURCE/rel,[mode])
    pins = criteria(SOURCE,orders)
    require(orders==part and pins==criteria(SOURCE/rel,part) and saved["keys"]==[KEY] and
            set(saved["points"])=={"points/q1.json","restore/q1/q1.json"},"branch scope")
    site = inspect(root,KEY,BASE,71,{})
    point = saved["points"]["restore/q1/q1.json"]
    a,(o,b,_) = measured(root,KEY,BASE,site)
    z,(other,d,_) = measured(dest,KEY,mode,site,point)
    require(o==other and point["state"]==pin["state"] and
            z["production_ns"]-z["cut_ns"]+pin["wall_ns"]<=runtime.allocation(mode)["seconds"]*10**9
            and a["wall_ns"]+z["wall_ns"]<=saved["elapsed_ns"],"continuation")
    cold = dict(z.pop("prefix"),calls=0,input_tokens=0,output_tokens=0,inference_ns=0)
    z.update(cold=cold,total=total(a["prefix"],z["tail"]))
    if exam:
        cases = decode(snapshot(exam,pins)[KEY+".exam.json"])
        return {KEY:dict(primary=score(o,b,cases),alternative=score(o,d,cases))}
    return dict(orders={KEY:dict(primary=a,alternative=z)},actual=total(a["total"],total(cold,z["tail"])),
                process_cpu_ns=a["process_cpu_ns"]+z["process_cpu_ns"],elapsed_ns=saved["elapsed_ns"])


if __name__=="__main__":
    if sys.argv[1]=="report":
        sys.stdout.buffer.write(encode(report(*map(Path,sys.argv[2:]))))
    else:
        run(Path(sys.argv[1]))
