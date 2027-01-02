"""Start from old order-bound observations or reserve them in an ordinary run."""
from pathlib import Path
import sys
from time import monotonic_ns
from zipfile import ZipFile
from bench_playbook import cohort
from cpe.plant import decode, digest, encode, read, require, save_new
from cpe.studio import components, runtime
from study_compare274 import counts
from study_fork274 import campaign, signature

KNOWN = {"e267":"q1","e269":"q1","e275":"q2"}
ARMS = ("basejointdutya","basewholedutya")
BASE = "baseretunea"


def opening(root,mode,key):
    """Bind ONLY the first two results to their observed operations and held sources."""
    with ZipFile(root/(mode+".zip")) as z:
        p = key+"/runs/job/"
        raw = z.read(key+"/input.json")
        cfg = decode(z.read(p+"objective.json"))
        require(cfg["installation"]==runtime.adapter(mode).profile and cfg["mode"]==mode
                and cfg["limits"]==runtime.allocation(mode) and cfg["seed"]==71,"profile")
        nodes = decode(z.read(p+"g3.json"))["material"]["trial_graph"]["nodes"]
        events = []
        for line in z.read(p+"events.jsonl").splitlines():
            row = decode(line)
            if row["event"]=="Inference" and row["details"]["number"]==3:
                break
            events.append(row)
        bound = decode(z.read(key+".json"))["production_ns"]
    duties = sorted((v["value"]["slot"],r,v["value"]) for r,v in nodes.items()
                    if v["kind"]=="duty-result" and v["value"]["slot"]<=2)
    costs = counts(events)
    if len(duties)!=2 or costs["tools"]!=2 or costs["calls"]!=2:
        return
    order = decode(raw)
    facts = components.reconsideration(order,[v for i,r,v in duties],costs["output_tokens"])
    lim = cfg["limits"]
    left = dict(calls=lim["calls"]-2,tools=lim["tools"]-3,
                output=lim["output"]-costs["output_tokens"],
                tokens=lim["tokens"]-costs["input_tokens"]-costs["output_tokens"])
    from cpe.studio import reframe
    if not (facts and reframe.reconsider(order,{"observed":[]},"concise") and
            left["calls"]>=3 and left["tools"]>=4 and left["tokens"]>=3*lim["context"]
            and left["output"]>=4800):
        return
    history = dict(duties={v["target"]:r for i,r,v in duties},evidence=facts)
    return dict(state=signature(raw,mode,history,events,left),events=events,wall_ns=bound,kind="duties")


def known(area):
    for era,key in KNOWN.items():
        initial = opening(Path("records",era),BASE,key)
        require(initial,"lost comparison")
        # No historic wall clock at this exact point. Debit the full old
        # production time as a conservative ceiling, never as measured spend.
        save_new(area/(era+".json"),encode({k:v for k,v in initial.items() if k!="events"}))
        for mode in ARMS:
            path = Path(era,mode)
            campaign(Path("examples/e276")/path,area/"live"/path,
                     area/"restore"/path,mode,initial,duties=True)


def unseen(area):
    source = Path("examples/e277")
    reserved = campaign(source,area/"live",area/"points",BASE,duties=True)
    for key,state in reserved.items():
        mode = ARMS[0] if state["kind"]=="duties" else "baseanchora"
        path = source/"offers"/mode/key
        _,part = cohort(path,[mode])
        require(part=={key:read(source/(key+".json"))},"different order")
        campaign(path,area/"forks"/key,area/"restore"/key,mode,state,duties=True)


if __name__=="__main__":
    area = Path(sys.argv[1])
    start = monotonic_ns()
    {"e276":known,"e277":unseen}[area.name](area)
    save_new(area/"comparison.json",encode(dict(elapsed_ns=monotonic_ns()-start,
        points={str(p.relative_to(area)):decode(read(p)) for f in ("points","restore")
                for p in (area/f).rglob("*.json")})))
