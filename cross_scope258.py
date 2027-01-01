"""Ask for one independent G1 probe. Products are never in the question."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import instruments,links
from cross_e108 import trial
from study_outcome import receipts


def source(n,k,b):
    if n==257:
        return decode(read(Path("records/e257/contrast.json")))["use"+b]["trial"]["product"]
    return receipts(Path("records/e251"),"baseretune"+b,k)[1]["current"]


def run(folder,fixed=None,*,omit=False):
    rows = {}
    for n,k in ((257,"q1"),(251,"q2")):
        raw = read(Path(f"examples/e{n}/{k}.json"))
        order = decode(raw)
        if omit:
            order = dict(order,api=[dict(name=a["name"],purpose=a["purpose"]) for a in order["api"]])
        fields = {k:dict(type="string") for k in ("premise","xs","first","second")}
        prompt = ("Design one small legal input testing a consequence of the shared requirements "
                  "that the public examples may miss. Derive both reports from the requirements "
                  "alone. State the premise in one sentence. Give xs, first and second (API order) "
                  "as strings containing JSON values. Never give code. Original data:\n"+
                  instruments.compact(order))
        msg = dict(format="json",schema=links.format_object(fields),text=prompt.replace("<|","< |"))
        for b,seed in zip("ab",(71,83)):
            label = f"e{n}"+b
            body = source(n,k,b)
            old = fixed[label] if fixed is not None else None
            ticks = cpu()
            # Recheck the *unchanged* archive with ordinary public examples. The new
            # answer is data only. Do not test a proposed expectation in this pass.
            item = trial(raw,label,(msg,seed),old and old["trial"],arm="baseunit",
                         maximum=450,assemble=lambda _:body)
            cost = old["cpu_ns"] if old else cpu()-ticks
            call, = [e["details"] for e in item["events"] if e["event"]=="Inference"]
            proposal = links.read_reply(call["response"]["text"],fields)
            data = dict(message=version(msg),cpu_ns=cost,trial=item,proposal=proposal)
            rows[label] = data
            if not old:
                save_new(folder/label,encode(data))
                print(label,flush=True)
    require(fixed is None or encode(fixed)==encode(rows),"different transcript")
    return rows


if __name__=="__main__":
    action,name,variant = sys.argv[1:]
    require(variant in ("scope","omit"),"condition")
    path = Path(name)
    if action=="run":
        path.mkdir(mode=0o700)
        save_new(path/(variant+".json"),encode(run(path,omit=variant=="omit")))
    else:
        require(action=="check","action")
        sys.stdout.buffer.write(encode(run(path.parent,decode(read(path)),omit=variant=="omit")))
