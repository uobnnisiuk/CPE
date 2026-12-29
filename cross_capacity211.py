"""Replay production prompts and vary the device or the visibility of a retained product."""
from pathlib import Path
import sys

from bench_playbook import cpu
from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import bridge, instruments, workshop
from cpe.studio.work import content
from cross_e108 import trial
from study_outcome import receipts
from study_relations205 import material, selected


def origin(n):
    order,book = material(n,"q1","a",None)
    _,_,calls = receipts(Path(f"records/e{n}"),"baseunita","q1")
    pos = {209:2,210:4}[n]
    d = selected(book[:pos])
    job = bridge.opportunity(order,d)
    require(job and book[pos]["base"]==d["number"]==pos and
            book[pos]["plan"]["target"]==job["target"],"prefix")
    return order,d,job,calls,book,pos


def plan(n,mode):
    order,d,job,calls,book,pos = origin(n)
    index = 0 if mode=="direct" else pos
    call = calls[index]
    msg = call["message"].copy()
    head = msg.get("start","")
    def assemble(reply):
        if not index:
            return content(reply,order)
        source = reply if reply.lstrip().startswith(head.rstrip()) else head+reply
        return content(workshop.combine(d,job["target"],content(source,order)),order)
    require(assemble(call["response"]["text"])==book[index]["text"]
            and call["maximum"]==1600 and call["seed"]==71+index,"production binding")
    if mode=="visible":
        msg["text"] += ("\nCurrent module (data):\n"+d["text"]+
            "\nPublic examples aligned by input: xs, history returned by "+job["provider"]+
            ", needed by "+job["target"]+":\n"+instruments.compact(job["examples"])+
            "\nDecide which operations the available code has already performed and what "
            "remains. Use it if appropriate. Complete only the requested indented body.")
        msg["text"] = msg["text"].replace("<|","< |")
    return order,call,msg,assemble


def collect(root,records=None):
    results = {}
    for size,modes in (("large",("direct","local","visible")),("base",("visible",))):
        for n in (210,209):
            for mode in modes:
                k = f"{n}-{size}-{mode}"
                order,call,msg,assemble = plan(n,mode)
                path = root/k
                saved = records[k] if records is not None else decode(read(path)) if path.exists() else None
                start = cpu()
                row = trial(encode(order),k,(msg,call["seed"]),saved and saved["call"],
                            record_unusable=True,maximum=call["maximum"],assemble=assemble,arm=size+"unit")
                elapsed = saved["cpu_ns"] if saved else cpu()-start
                require(type(elapsed) is int and elapsed>0,"CPU")
                results[k] = dict(call=row,cpu_ns=elapsed,request=version(msg))
                if not saved:
                    save_new(path,encode(results[k]))
                    print(k,row["input"],row["output"],row["wall_ns"],flush=True)
    require(records is None or results==records,"drift")
    return results


def assess(rows,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    scores = {}
    for n in (209,210):
        order,d,job,calls,book,pos = origin(n)
        bank = snapshot(private/f"e{n}/exam",decode(read(Path(f"records/e{n}/results.json")))["criteria"])
        cases = decode(bank["q1.exam.json"])
        def score(text):
            ids = outcomes(order,text,cases)
            public = instruments.incident(order,text)
            return dict(passed=None if ids is None else len(ids),public=public["verdict"],
                        layout=public.get("layout"),product=version(text))
        for k,i in (("direct",0),("local",pos),("held",pos-1)):
            scores[f"{n}-base-{k}"] = score(book[i]["text"])
        for k,r in rows.items():
            if k.startswith(str(n)):
                scores[k] = score(r["call"]["product"])
    return scores


if __name__=="__main__":
    mode,file,*args = sys.argv[1:]
    path = Path(file)
    if mode=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"sessions.json",encode(collect(path)))
    else:
        require(mode in ("check","assess"),"mode")
        data = collect(path.parent,decode(read(path)))
        if mode=="assess":
            data = assess(data,Path(args[0]))
        sys.stdout.buffer.write(encode(data))
