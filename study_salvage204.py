"""Known-order dry run. Lock the plan and all public choices before private measurement."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, emission, instruments, pool, salvage
from cross_lines202 import joined
from study_outcome import receipts


def screen(order,text,number):
    check = instruments.incident(order,text)
    trace = branching.trace(order,check)
    return dict(number=number,text=text,screen=check,trace=trace,
                units=branching.files(text,trace["calls"]))


def samples():
    for era in (190,193,196,200,202,203):
        root = Path(f"records/e{era}")
        for mode in ("baseunita","baseunitb"):
            for entry in decode(read(Path("examples")/root.name/"manifest.json"))["orders"]:
                key = entry["key"]
                order,data,_ = receipts(root,mode,key)
                yield root.name,key,mode,order,list(data["attempts"])
    root = Path("records/e202")
    for tag,packet in decode(read(root/"arrays.json")).items():
        key,suffix = tag.split("-")
        mode = "baseemit"+suffix
        order,data,_ = receipts(root,mode,key)
        book = list(data["attempts"])
        reply, = [e["details"]["response"]["text"] for e in packet["events"]
                  if e["event"]=="Inference"]
        extra = screen(order,emission.render(order,joined(reply)),len(book)+1)
        book.append(dict(extra,selected=book[-1]["selected"]))
        yield root.name,key,mode,order,book
    for mode in ("basefolda","basefoldb"):
        order,data,_ = receipts(Path("records/e200"),mode,"q2")
        yield "e200","q2",mode,order,list(data["attempts"])


def replay():
    rows = {}
    for era,key,mode,order,book in samples():
        def evidence(item):
            return dict(step=item["number"],source=version(item["text"]),
                        public=item["trace"]["passed"],complete=sorted(pool.complete(item)))
        baseline = book[-1]["selected"]
        row = rows["/".join((era,key,mode))] = dict(start=baseline,initial=list(map(evidence,book)),extra=[])
        for _ in range(3):
            pair = next(salvage.options(order,book),None)
            if not pair:
                break
            plan,text = pair
            old = book[plan["active"]-1]
            item = screen(order,text,len(book)+1)
            kept = salvage.observed(item) and set(item["trace"]["passed"])>set(old["trace"]["passed"])
            item["selected"] = item["number"] if kept else old["number"]
            row["extra"].append(dict(**evidence(item),plan=plan,text=text,kept=kept))
            book.append(item)
        row["end"] = book[-1]["selected"]
    return rows


def assess(path,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    rows = decode(read(path))
    require(replay()==rows,"public decision drift")
    result,banks = {},{}
    for era,key,mode,order,book in samples():
        token = "/".join((era,key,mode))
        row = rows[token]
        if not row["extra"]:
            continue
        if era not in banks:
            criteria = decode(read(Path("records")/era/"results.json"))["criteria"]
            banks[era] = snapshot(private/era/"exam",criteria)
        cases = decode(banks[era][key+".exam.json"])
        texts = [d["text"] for d in book]+[e["text"] for e in row["extra"]]
        needed = {row["start"],row["end"]}
        for e in row["extra"]:
            needed.update([e["step"],*e["plan"]["inputs"]])
        def assess_one(source):
            hit = outcomes(order,source,cases)
            return dict(source=version(source),count=None if hit is None else len(hit))
        result[token] = {str(i):assess_one(texts[i-1]) for i in sorted(needed)}
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(replay() if len(sys.argv)==1 else assess(*map(Path,sys.argv[1:]))))
