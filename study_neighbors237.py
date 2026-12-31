"""After closure only. Search for minimal counterexamples to dependence on a local view."""
from itertools import product,groupby,accumulate
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require
from cpe.studio import linked_worker
from study_scope237 import POSTER,SLIDES


def press(xs):
    minutes = []
    for _,run in groupby(xs):
        for i,_ in enumerate(run):
            if not minutes:
                minutes.append(4)
            elif i==0:
                minutes.append(6)
            else:
                minutes.append(3 if i%4==0 else 1)
    return list(accumulate(minutes)),minutes


def show(xs):
    # Allocate links directly from the two budgets. Then count seconds on a timeline.
    balance = [x-1 for x in xs]
    starts = [0] if xs else []
    for i in range(1,len(xs)):
        for k in range(3,-1,-1):
            if min(balance[i-1],balance[i])>=k:
                break
        balance[i-1] -= k
        balance[i] -= k
        starts.append(starts[-1]+xs[i-1]-k)
    spans = [range(s,s+x) for s,x in zip(starts,xs)]
    return starts,[sum(sum(t in other for other in spans)==1 for t in span) for span in spans]


def survey(era,key,code,reference,alphabet,depth):
    order = decode(read(Path("examples")/era/(key+".json")))
    names = [s.split("(")[0][4:] for s in code]
    for api in order["api"]:
        index = names.index(api["name"])
        for t in api["tests"]:
            require(reference(*t["args"])[index]==t["expected"],"inconsistent example")
    views = {v:{} for v in ("now","with_input","with_previous","with_next","with_neighbors")}
    clashes = {}
    batch = []
    def check():
        specs = [dict(name=name,args=["xs"],uses=[],tests=[
                dict(args=[list(xs)],expected=r[j]) for xs,r in batch])
                for j,name in enumerate(names)]
        result = linked_worker.inspect("\n".join(code),specs,observe=True)
        require(result["verdict"]=="Pass" and result["checked"]==2*len(batch),
                "source inconsistent with separate derivation")
        batch.clear()
    count = 0
    for length in range(depth+1):
        for xs in product(range(1,alphabet+1),repeat=length):
            upstream,needed = r = reference(xs)
            batch.append((xs,r))
            count += 1
            if len(batch)==128:
                check()
            for i,v in enumerate(upstream):
                before = (upstream[i-1],xs[i-1]) if i else ()
                after = tuple(upstream[i+1:i+2])
                for name,obs in dict(now=v,with_input=(v,xs[i]),
                        with_previous=(v,xs[i],before),with_next=(v,xs[i],after),
                        with_neighbors=(v,xs[i],before,after)).items():
                    if name in clashes:
                        continue
                    sample = dict(xs=xs,position=i+1,required=needed[i])
                    prior = views[name].setdefault(obs,sample)
                    if prior["required"]!=needed[i]:
                        clashes[name] = dict(observed=obs,first=prior,other=sample)
    if batch:
        check()
    return dict(depth=depth,alphabet=alphabet,verified_lists=count,
                observations={k:clashes.get(k) for k in views})


if __name__=="__main__":
    sys.stdout.buffer.write(encode(dict(e196=survey("e196","q3",POSTER,press,6,5),
                                        e215=survey("e215","q1",SLIDES,show,20,3))))
