"""Post-production matched-seed repairs on all historical within-function mixed gains."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, save_new
from cpe.studio import branching, construct, instruments as io, workshop
from cpe.studio.work import content
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import snapshot
from study_movement153 import outcomes
from study_outcome import receipts

CASES = {"e140":("w1","isolateunit",4,75), "e148":("s1","exemplify",3,76),
         "e153":("y1","isolateunit",3,74)}


def setup(era,condition):
    key,mode,index,seed = CASES[era]
    root = Path("records")/era
    pins = decode(read(root/"results.json"))
    require(digest(read(root/(mode+".zip")))==pins["archives"][mode],"archive drift")
    order,book,calls = receipts(root,mode,key)
    alt = book["attempts"][index-1]
    base = book["attempts"][alt["base"]-1]
    require(alt["selected"]==base["number"] and alt["added"] and alt["lost"]
            and calls[alt["calls"]-1]["seed"]+1==seed,"not a rejected mixed repair")
    unit = construct.frontier(order,base)[0]
    base["units"] = branching.files(base["text"],base["trace"]["calls"])
    prompt = branching.instructions(order,plan=dict(route="local",target=unit))
    head = prompt["start"] = "def "+unit+"(xs):\n"
    ending = "\nOnly the function body remains to be completed. No other definitions."
    if era!="e148":
        control = calls[alt["calls"]]
        require(control["seed"]==seed and control["message"]==dict(prompt,text=prompt["text"]+ending),
                "local contract drift")
    packet = construct.comparison_prompt(base,base,alt)
    prefix,info,tail = packet.split("\n",3)[1:]
    fields = decode(info.encode())
    examples = fields["examples"]
    ids = {(r["name"],r["case"]):r["id"] for r in base["trace"]["conditions"]}
    visible = [ids[r["function"],r["example"]] for r in examples]
    require(set(alt["added"]+alt["lost"])<=set(visible) and "Active code:" in tail and
            ("Last change" in tail)==(era=="e148"),"incomplete treatment")
    require(condition in ("current","both"),"scope")
    if condition=="current":
        del fields["passed_proposed"]
        for example in examples:
            del example["proposed"]
        packet = "\n"+prefix+"\n"+io.compact(fields)+"\n"+tail.split("\nLast change")[0]
    prompt["text"] = (prompt["text"]+packet+ending).replace("<|","< |")

    def combine(raw):
        reply = raw if raw.lstrip().startswith(head.rstrip()) else head+raw
        return content(workshop.combine(base,unit,content(reply,order)),order)

    return order,base,alt,unit,prompt,combine,pins["criteria"]


def sample(era,condition,record=None):
    order,_,_,_,msg,assemble,_ = setup(era,condition)
    return trial(encode(order),era+"-"+condition,(msg,CASES[era][-1]),record,
                 maximum=1600,record_unusable=True,assemble=assemble)


def assess(records,private=None):
    require(records.keys()=={e+"-"+c for e in CASES for c in ("current","both")},"missing condition")
    results = {}
    for label,row in records.items():
        era,condition = label.split("-")
        order,base,alt,unit,_,_,criteria = setup(era,condition)
        require(sample(era,condition,row)==row,"replay")
        view = branching.trace(order,row["public"])
        before = set(base["trace"]["passed"])
        after = set(view["passed"])
        files = branching.files(row["product"],view["calls"])
        changed = set(files) ^ set(base["units"])
        changed.update(k for k,v in files.items() if base["units"].get(k)!=v)
        ready = bool(files) and not (changed-{unit}) and after>=before
        result = dict(base=base["number"],target=unit,donor=alt["number"],passed=sorted(after),
                      witnessed_before=sorted(before),new_in_donor=alt["added"],
                      retained_and_recovered=ready and set(alt["added"])<=after,
                      observed=all(r["result"]!="unobserved" for r in view["conditions"]),
                      admissible=ready, public_pass=row["public"]["verdict"]=="Pass")
        if private:
            tests = decode(snapshot(private/era/"exam",criteria)[CASES[era][0]+".exam.json"])
            old = outcomes(order,base["text"],tests)
            now = outcomes(order,row["product"],tests)
            result["technical"] = evaluate(order,row["product"],tests)
            if old is not None and now is not None:
                result["independent"] = dict(before=len(old),after=len(now),lost=len(old-now),
                    gained=len(now-old),total=sum(map(len,tests.values())))
        results[label] = result
    return dict(records=records,results=results)


if __name__=="__main__":
    cmd,path,*args = sys.argv[1:]
    path = Path(path)
    if cmd=="generate":
        require(not args and not path.exists(),"new run only")
        save_new(path,encode(sample(*path.name.split("-"))))
    elif cmd=="grade":
        cases = {k:decode(read(path/k)) for k in (e+"-"+c for e in CASES for c in ("current","both"))}
        save_new(Path(args[1]),encode(assess(cases,Path(args[0]))))
    else:
        require(cmd=="check","command")
        data = decode(read(path))
        rebuilt = assess(data["records"],Path(args[0]) if args else None)
        require(rebuilt["results"].keys()==data["results"].keys() and all(
            data["results"][k].get(field)==v for k,r in rebuilt["results"].items()
            for field,v in r.items()),"changed findings")
        sys.stdout.buffer.write(encode(data))
