"""After E133 release: replay the same local writing context with inputs removed."""
import sys
from pathlib import Path
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, save_new, version
from cpe.studio import branching
from cpe.studio.work import content
from cpe.studio.workshop import combine
from cross_e108 import trial
from exam_studio import evaluate
from studio_evidence import snapshot


def cases():
    root = Path("records/e133")
    original = decode(read(root/"results.json"))
    archive = root/"construct.zip"
    require(digest(read(archive))==original["archives"]["construct"],"archive")
    with ZipFile(archive) as z:
        for key in sorted(original["arms"]["construct"]):
            prefix = key+"/runs/job/"
            calls = [e["details"] for e in map(decode,z.read(prefix+"events.jsonl").splitlines())
                     if e["event"]=="Inference"]
            if [c["node"] for c in calls[:3]]!=["draft","backward","construct"]:
                continue
            raw = z.read(key+"/input.json")
            data = decode(z.read(prefix+"g3.json"))["material"]
            a,b = data["attempts"][:2]
            target = b["plan"]["target"]
            m = calls[2]["message"]
            require([c["seed"] for c in calls[:3]]==[71,72,73] and
                    m["start"]=="def "+target+"(xs):\n","unexpected operation")
            body = m["text"]
            head,sep,tail = body.partition("\nRequired results and observed values")
            facts,sep2,plan = tail.partition("\nPossible design, check the assumptions yourself: ")
            idea,sep3,closing = plan.rpartition("\nOnly the function body remains")
            require(sep and sep2 and sep3 and idea==calls[1]["response"]["text"],"prompt split")
            end = sep3+closing
            plans = {"independent":(calls[0]["message"],73),
                     "local":(dict(m,text=head+end),73),
                     "observed":(dict(m,text=head+sep+facts+end),73),
                     "full71":(m,71)}
            order = decode(raw)
            a["units"] = branching.files(a["text"],a["trace"]["calls"])
            def assemble(reply,a=a,order=order,target=target,start=m["start"]):
                source = reply if reply.lstrip().startswith(start.rstrip()) else start+reply
                return content(combine(a,target,content(source,order)),order)
            require(assemble(calls[2]["response"]["text"])==b["text"],"composition")
            yield key,raw,plans,assemble


def run(prior=None):
    results = {}
    for key,raw,plans,assemble in cases():
        results[key] = {}
        for name,plan in plans.items():
            record = prior[key][name] if prior is not None else None
            results[key][name] = trial(raw,name,plan,record,record_unusable=True,
                maximum=1600,assemble=None if name=="independent" else assemble)
    require(len(results)==2,"coverage")
    return results


def check(path,exam=None):
    original = decode(read(Path("records/e133/results.json")))
    records = decode(read(path))
    require(run(records)=={k:{n:{f:v for f,v in t.items() if f!="technical"} for n,t in r.items()} for k,r in records.items()},"replay")
    private = snapshot(exam,original["criteria"]) if exam else None
    report = {}
    for key,raw,plans,assemble in cases():
        scores = {}
        for name,item in records[key].items():
            if private is not None:
                outcome = evaluate(decode(raw),item["product"],decode(private[key+".exam.json"]))
                require(item["technical"]==outcome,"grade drift")
            grade = item["technical"]
            scores[name] = dict(passed=grade["verdict"]=="Pass",seed=item["seed"],
                    public=item["public"]["verdict"],wall_ns=item["wall_ns"],
                    tokens=item["input"]+item["output"],product=version(item["product"]))
        report[key] = scores
    return report


if __name__=="__main__":
    cmd,path,*args=sys.argv[1:]
    path=Path(path)
    if cmd=="generate":
        require(not path.exists(),"existing diagnostic")
        save_new(path,encode(run()))
    elif cmd=="grade":
        sample = decode(read(path))
        require(sample==run(sample),"sample drift")
        pins = decode(read(Path("records/e133/results.json")))["criteria"]
        files = snapshot(Path(args[0]),pins)
        for key,raw,_,_ in cases():
            for row in sample[key].values():
                row["technical"] = evaluate(decode(raw),row["product"],decode(files[key+".exam.json"]))
        save_new(Path(args[1]),encode(sample))
    elif cmd=="check":
        sys.stdout.buffer.write(encode(check(path,Path(args[0]) if args else None)))
    else:
        raise ValueError(cmd)
