"""Research-side G1 cross-check on a known order after the diagnostic was sealed."""
from pathlib import Path
import sys
from decimal import Decimal, ROUND_HALF_UP, ROUND_CEILING

from cpe.plant import decode,encode,read,require,version
from cpe.studio import linked_worker
from cross_question240 import conditions


def expected(x):
    # Independently weigh the tint then charge for any remaining fraction of a batch.
    dye = int((Decimal(x)/8).to_integral_value(rounding=ROUND_HALF_UP))
    paint = x+dye
    return dye,paint+int((Decimal(paint)/20).to_integral_value(rounding=ROUND_CEILING))


def comparison(path):
    jobs = decode(read(path))["calls"]
    rows = {}
    for era,key,b,order,_,first,whole,local in conditions():
        if (era,key)!=("e238","q1"):
            continue
        require(version(order)=="c82945de260466f3855d9657d2e5c92afb5d02bc9ffb9230a5f3c708fdf0bfaf",
                "different G1")
        names = [f["name"] for f in order["api"]]
        versions = dict(first=first["text"],direct=whole["text"],local=local["text"])
        for kind in ("question","observed"):
            job = jobs["-".join((era,key,b,kind))]["record"]
            if job["public"]["checked"]:
                versions[kind] = job["product"]
        results = rows[b] = {}
        examples = [a["args"][0] for a in order["api"][0]["tests"]]
        # Every legal magnitude in 250 ordered lists. The individual observations
        # do not establish correctness in other contexts or permutations.
        groups = [[]]+examples+[list(range(x,x+20)) for x in range(1,5001,20)]
        reference = [[expected(x) for x in xs] for xs in groups]
        for i,xs in enumerate(examples,1):
            for j,api in enumerate(order["api"]):
                require(api["tests"][i-1]==dict(args=[xs],expected=[p[j] for p in reference[i]]),
                        "published rule disagreement")
        for label,text in versions.items():
            measurements = []
            for i in range(0,len(groups),8):
                batch = groups[i:i+8]
                seen = linked_worker.sample(text,dict(names=names,probes=batch))
                require(seen and len(seen)==len(batch),"unobserved group")
                for xs,row in zip(batch,seen):
                    require(all(len(row[k])==len(xs) and all(type(x) is int for x in row[k])
                                for k in names),"unexpected shape")
                    measurements.append(list(zip(*(row[k] for k in names))))
            row = results[label] = dict(product=version(text),published=measurements[1:5],
                                         empty=measurements[0]==[],measurements=version(measurements))
            pairs = [(a,b) for actual,want in zip(measurements[5:],reference[5:])
                     for a,b in zip(actual,want,strict=True)]
            require(len(pairs)==5000,"incomplete sweep")
            row.update(joint=sum(a==b for a,b in pairs),
                       by_report=[sum(a[j]==b[j] for a,b in pairs) for j in range(2)])
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(comparison(Path(sys.argv[1]))))
