"""Compare continuations from one measured state, outside production policy.

The normal run seals the shared observations before requesting the whole retry.
Only that prefix can be replayed. A second cold process repeats the public checks,
charges the same budgets, and makes every subsequent inference for real.
"""
from pathlib import Path
import sys
from time import monotonic_ns

from bench_playbook import cohort, cpu
from bench_studio import PROTOCOL
from cpe.plant import decode, digest, encode, read, require, save_new, version
from cpe.studio import construct, runtime, session


def operations(events):
    return [dict(event=e["event"], details={k:v for k,v in e["details"].items()
                 if k!="elapsed_ns"}) for e in events if e["event"] in ("Inference","Tool")]


def signature(raw, mode, history, events, left):
    device = runtime.adapter(mode)
    return dict(order=digest(raw), installation=version(device.profile), limits=runtime.allocation(mode),
                seed=runtime.OPERATING[mode][2], attempts=version(history),
                operations=version(operations(events)), remaining=left)


class Continuation:
    """Use the existing bound transcript solely up to the saved decision."""
    def __init__(self, device, prefix):
        self.device = device
        self.profile = device.profile
        self.tape = runtime.Transcript(self.profile, prefix, adapter=device)
        self.live = False

    def count(self, *args):
        return (self.device if self.live else self.tape).count(*args)

    def generate(self, *args):
        return (self.device if self.live else self.tape).generate(*args)


def trial(room, raw, mode, mark, shared=None, *, duties=False):
    """Run one root or one continuation. No exam, grades or later responses as inputs."""
    begin, ticks = monotonic_ns(), cpu()
    times = []
    prefix = []
    cut = {}

    class Comparison(runtime.Studio):
        def __init__(self, guard, model, arm):
            if shared:
                model = Continuation(model, shared["events"])
            super().__init__(guard, model, arm)

        def before_retry(self, order, active, history):
            if duties=="use" or cut or not construct.recovered_task(order,active,history):
                return
            self.reserve(history)

        def before_renew(self, evidence, facts):
            if duties is True and not cut:
                self.reserve(dict(duties=evidence,evidence=facts))

        def before_representation(self, history, proof):
            if duties=="view" and not cut:
                self.reserve(dict(assembly=history,proof=proof))

        def before_use(self, drafts):
            if duties=="use" and not cut:
                self.reserve(dict(before_use=drafts))

        def reserve(self, history):
            rows = list(map(decode,read(self.log.path/"events.jsonl").splitlines()))
            point = signature(raw, mode, history, rows, session.allowance(self))
            if shared:
                if self.model.tape.rows or point != shared["state"]:
                    raise RuntimeError("not the reserved state")
                self.model.live = True
            else:
                prefix.extend(rows)
            cut.update(state=point, wall_ns=monotonic_ns()-begin, cpu_ns=cpu())
            cut["cpu_ns"] -= ticks
            if shared:
                # No extra production seconds from using cached responses.
                self.guard.deadline -= max(0,shared["wall_ns"]-cut["wall_ns"])/1e9
            if duties:
                cut["kind"] = "use" if duties=="use" else ("view" if duties=="view" else "duties") if isinstance(history,dict) else "material"
            save_new(mark,encode(cut))

    stats = runtime._produce(room,raw,mode,times,Comparison)
    finished = monotonic_ns()
    require(runtime.verify(room,raw,mode)==stats,"replay drift")
    end = monotonic_ns()
    require(not shared or cut,"no switch to live inference")
    if not cut:
        save_new(mark,encode(None))
    meter = dict(production_ns=finished-begin,verification_ns=end-finished,elapsed_ns=end-begin,
                 cpu_ns=cpu()-ticks,manifest=digest(read(room/"runs/job/manifest.json")),
                 trial_ns=[t-begin for t in times])
    if cut:
        require(decode(read(mark))==cut,"changed reservation")
        if shared:
            require(meter["production_ns"]-cut["wall_ns"]+shared["wall_ns"] <=
                    runtime.allocation(mode)["seconds"]*10**9,"continuation time")
    return meter, (dict(cut,events=prefix) if prefix else None)


def campaign(source, root, marks, mode, shared=None, *, duties=False):
    pin, orders = cohort(source,[mode])
    require(not shared or len(orders)==1,"one comparison per opportunity")
    (root/mode).mkdir(mode=0o700,parents=True)
    marks.mkdir(mode=0o700,parents=True)
    reserved = {}
    for index,(key,raw) in enumerate(orders.items(),1):
        require(cohort(source,[mode])==(pin,orders),"order drift")
        meter, state = trial(root/mode/key,raw,mode,marks/(key+".json"),shared,duties=duties)
        ticket = dict(meter,sequence=index,mode=mode,key=key,cohort=pin,attachment=digest(raw))
        save_new(root/mode/(key+".json"),encode(ticket))
        if state:
            reserved[key] = state
        print(mode,key,"sealed",flush=True)
    require(cohort(source,[mode])==(pin,orders),"changed campaign")
    save_new(root/"campaign.json",encode(dict(protocol=PROTOCOL,cohort=pin,modes=[mode])))
    return reserved


def run(source, area):
    start = monotonic_ns()
    mode, = decode(read(source/"manifest.json"))["modes"]
    require(mode in ("baseretunea","baseretuneb"),"wrong reference")
    reserved = campaign(source,area/"live",area/"points",mode)
    for key, state in reserved.items():
        branch = source/"forks"/key
        target = "baseanchor"+mode[-1]
        _,subset = cohort(branch,[target])
        require(list(subset)==[key] and subset[key]==read(source/(key+".json")),"changed order")
        campaign(branch,area/"forks"/key,area/"restore"/key,target,state)
    save_new(area/"comparison.json",encode(dict(elapsed_ns=monotonic_ns()-start,
        keys=list(reserved),points={str(p.relative_to(area)):decode(read(p))
        for f in ("points","restore") for p in (area/f).rglob("*.json")})))


if __name__=="__main__":
    run(*map(Path,sys.argv[1:]))
