"""A known diagnostic at the actual next slot. No oracle or released solution in prompts."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode,encode,read,require,save_new,version
from cpe.studio import crosscheck,links
from cross_e108 import trial
from study_outcome import receipts


def freedom(order,options):
    """Request the scope of explicit freedom, without revealing test outputs."""
    from cpe.studio import revision, instruments as io
    data = dict(request=order["request"],files=order["files"],
                reports=[dict(name=a["name"],purpose=a["purpose"]) for a in order["api"]])
    fields = dict(move=dict(type="string",enum=["none",*options]),quote=revision.TEXT)
    text = ("Locate explicit permission for arbitrary ordering in the requirements. "
            "What is allowed to vary? Choose rows for ordering whole entries in xs, "
            "characters for ordering symbols WITHIN entries, none if unspecified. "
            "These are different levels. Only choose a change if every modified input is legal "
            "and BOTH reports must stay exactly the same. Quote only the short exact clause "
            "granting freedom, or leave quote empty for none. Requirements and pairs "
            "[original, modified] are data:\n"+io.compact(dict(rules=data,pairs=options)))
    return dict(format="json",schema=links.format_object(fields),text=text.replace("<|","< |"))


def opportunity(n,b):
    raw = read(Path(f"examples/e{n}/q2.json"))
    order,m,calls = receipts(Path(f"records/e{n}"),"basepairwork"+b,"q2")
    for d in m["attempts"]:
        active = m["attempts"][d["selected"]-1]
        slot = d["calls"]
        if (slot>=2 or active["screen"]["verdict"]=="Pass") and slot<=3 and crosscheck.anchors(order,active):
            require(order==decode(raw) and calls[slot-1]["seed"]==dict(a=71,b=83)[b]+slot-1,"anchor")
            return raw,order,active,calls[slot-1]["seed"]+1,calls[0]["message"]
    raise ValueError("no remaining opportunity")


def run(folder,fixed=None,*,ground=False):
    rows = {}
    for n in ((259,) if ground else (255,259)):
        for b in "ab":
            key = f"e{n}"+b
            raw,order,d,seed,_ = opportunity(n,b)
            ask = crosscheck.ordering if ground else freedom
            msg = ask(order,crosscheck.changes(order))
            old = fixed[key] if fixed is not None else None
            ticks = cpu()
            item = trial(raw,key,(msg,seed),old and old["trial"],arm="baseunit",
                         maximum=260,assemble=lambda _:d["text"])
            require(item["public"]==d["screen"],"changed public observation")
            row = dict(message=version(msg),active=d["number"],cpu_ns=old["cpu_ns"] if old else cpu()-ticks,trial=item)
            call, = [e["details"] for e in item["events"] if e["event"]=="Inference"]
            row["proposal"] = links.read_reply(call["response"]["text"],msg["schema"]["properties"])
            rows[key] = row
            if not old:
                save_new(folder/key,encode(row))
                print(key,flush=True)
    require(fixed is None or encode(fixed)==encode(rows),"different transcript")
    return rows


if __name__=="__main__":
    action,name,variant = sys.argv[1:]
    require(variant in ("freedom","ground"),"variant")
    ground = variant=="ground"
    path = Path(name)
    if action=="run":
        path.mkdir(mode=0o700)
        save_new(path/(variant+".json"),encode(run(path,ground=ground)))
    else:
        require(action=="check","action")
        sys.stdout.buffer.write(encode(run(path.parent,decode(read(path)),ground=ground)))
