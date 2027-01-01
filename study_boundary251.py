"""After sealing only. Researcher chose the shared premise. No new production arm."""
from pathlib import Path
import sys

from cpe.plant import decode,digest,encode,read,require,version
from cpe.studio import instruments,salvage
from cpe.studio.work import content
from study_outcome import receipts

ROOT = Path("records/e251")


def choices():
    report = {}
    for key in ("q1","q2"):
        for b in "ab":
            o,d,c = receipts(ROOT,"baseifblocked"+b,key)
            order,base,calls = receipts(ROOT,"basereclaim"+b,key)
            first = next((i for i,t in enumerate(c) if t["node"]=="piece"),len(c))
            def signature(call):
                return [call[k] for k in ("seed","message","node","maximum","device","response")]
            require(first and order==o and list(map(signature,c[:first]))==
                    list(map(signature,calls[:first])),"unpaired commission")
            def seen(book):
                return [a for a in book["attempts"] if a["calls"]<=first]
            require(seen(d)==seen(base),"different public history")
            report[key+"-"+b] = dict(shared_calls=first,switched=first<len(c),
                observed=[a["number"] for a in seen(d) if salvage.observed(a)],
                retained=seen(d)[-1]["selected"],same_product=d["current"]==base["current"])
    return report


def wrap(original, name, i):
    header = "def "+name+"(xs):"
    helper = "part_"+str(i)
    require(original.startswith(header) and helper not in original,"unknown scope")
    return ("def "+helper+"(xs):"+original[len(header):]+"\n"+header+"\n"
            "    result = []\n"
            "    for i in range(len(xs)):\n"
            "        result.append("+helper+"(xs[:i+1])[-1])\n"
            "    return result\n")


def experiment():
    observed = {}
    for b in "ab":
        o,book,_ = receipts(ROOT,"baseunitfirst"+b,"q1")
        d = book["attempts"][0]
        names = [a["name"] for a in o["api"]]
        require(salvage.observed(d) and d["plan"]["route"]=="assemble" and
                set(names)==d["units"].keys() and len(names)==2
                and all(not a["uses"] for a in d["trace"]["calls"].values()),"source scope")
        for flags in (0,1,2,3):
            text = content("\n".join(wrap(d["units"][k],k,i+1) if flags & (1<<i)
                                     else d["units"][k] for i,k in enumerate(names)),o)
            require(flags or text==d["text"],"different base")
            observed[b+str(flags)] = dict(source=digest(d["text"].encode()),text=text,
                         g1=version(o),public=instruments.incident(o,text))
    return dict(decisions=choices(),orders=observed)


def score(path,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    data = decode(read(path))
    require(data==experiment(),"changed experiment")
    pins = decode(read(ROOT/"results.json"))["criteria"]
    tests = decode(snapshot(exam,pins)["q1.exam.json"])
    result = {}
    for b in "ab":
        o,_,_ = receipts(ROOT,"baseunitfirst"+b,"q1")
        sets = [outcomes(o,data["orders"][b+str(i)]["text"],tests) for i in range(4)]
        require(all(s is not None for s in sets),"unobserved")
        result[b] = dict(matches=list(map(len,sets)),loss=[len(sets[0]-s) for s in sets],
                         novel=len(sets[3]-sets[1]-sets[2]),union=len(sets[1]|sets[2]))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(experiment() if len(sys.argv)==1 else score(*map(Path,sys.argv[1:]))))
