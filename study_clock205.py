"""Known q3 only. Post-seal diagnostic of the two retained unit drafts.

No private cases, independent grades, inference, production selection or release.
Cell names give the origin of rain_totals, then the origin of record_hours.
The latter can ignore the former and calculate its own totals.
"""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, instruments, interventions, linked_worker
from cpe.studio.work import content


ROOT = Path("records/e205")
TOTALS, HOURS = "rain_totals", "record_hours"
PROBES = {
    "first_zero_then_tie":[0,0,0,0],
    "missing_masked_by_sum":[0,0,-1],
    "missing_with_nonnegative_sum":[2,1,-1],
    "delayed_first_record":[-1,1,1,1],
    "gap_then_lower":[2,2,2,-1,1,1,1],
    "gap_then_tie":[1,1,1,-1,1,1,1],
    "gap_then_higher":[1,1,1,-1,1,1,2],
}


def expected(xs):
    """Derive from the q3 request, both API purposes and station.md.

    Compare each complete window to every earlier complete window using
    original one-based end hours, including the hours with no reading.
    """
    require(len(xs)<=20 and all(type(x) is int and -1<=x<=30 for x in xs),"input domain")
    valid = {end:sum(xs[end-3:end]) for end in range(3,len(xs)+1) if -1 not in xs[end-3:end]}
    return {TOTALS:[valid.get(t,-1) for t in range(1,len(xs)+1)],
            HOURS:[t for t,x in valid.items() if all(x>v for earlier,v in valid.items() if earlier<t)]}


def selected(block,ceiling):
    with ZipFile(ROOT/("baseunit"+block+".zip")) as archive:
        order = decode(archive.read("q3/input.json"))
        book = decode(archive.read("q3/runs/job/g3.json"))["material"]
    number = book["attempts"][-1]["selected"]
    draft = book["attempts"][number-1]
    key = block+str(number)
    require(version(order)==ceiling["order"] and draft["number"]==number
            and book["current"]==draft["text"] and version(draft["text"])==ceiling["parents"][key]
            and draft["units"]==branching.files(draft["text"],draft["trace"]["calls"]),
            "selected product drift")
    return order,key,draft


def report():
    ceiling = decode(read(ROOT/"ceiling.json"))["e205/q3"]
    order,a,left = selected("a",ceiling)
    other,b,right = selected("b",ceiling)
    names = [api["name"] for api in order["api"]]
    require(order==other and names==[TOTALS,HOURS],"interface drift")
    for api in order["api"]:
        for test in api["tests"]:
            require(expected(test["args"][0])[api["name"]]==test["expected"],"public example drift")

    pair, = [trial for trial in ceiling["trials"] if trial["pair"]==[a,b]]
    products = {"aa":left["text"],"bb":right["text"]}
    for label,target in (("ba",TOTALS),("ab",HOURS)):
        source = content(interventions.transfer(order,left,right,{target}),order)
        route, = [p for p in pair["paths"] if p["base"]==a and p["api"]==target]
        require(route["donor"]==b and route["take"]==[target] and route["output"]==version(source)
                and ceiling["products"][version(source)]==source,"different swap")
        products[label] = source

    probes = {tag:dict(xs=xs,expected=expected(xs),actual={}) for tag,xs in PROBES.items()}
    cells = {}
    for label,text in products.items():
        screen = instruments.incident(order,text)
        trace = branching.trace(order,screen)
        require(screen["checked"]==8 and set(trace["calls"])==set(names),"incomplete public test")
        if label[0]!=label[1]:
            require(ceiling["checks"][version(text)]==dict(
                observed=True,passed=trace["passed"],public=screen["verdict"]),"ceiling drift")
        else:
            require(screen==(left if label=="aa" else right)["screen"],"parent drift")
        observations = linked_worker.sample(text,dict(names=names,probes=list(PROBES.values())))
        require(observations and len(observations)==len(probes),"incomplete isolated measurement")
        hits = {k:[] for k in names}
        joint = []
        for (tag,test),row in zip(probes.items(),observations,strict=True):
            require(row.keys()==set(names),"observation drift")
            test["actual"][label] = row
            for name in names:
                if encode(row[name])==encode(test["expected"][name]):
                    hits[name].append(tag)
            if all(tag in hits[name] for name in names):
                joint.append(tag)
        cells[label] = dict(source=version(text),public=trace["passed"],
                            record_calls=trace["calls"][HOURS]["uses"],hits=hits,both=joint)
    return dict(order=version(order),parents=dict(a=a,b=b),cells=cells,probes=probes)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
