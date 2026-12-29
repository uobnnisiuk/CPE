"""Researcher-supported E208 q3 diagnosis after sealing. No production or shipment.

Only the public order (including drying.md) and the two selected unit sources
determine the interventions. Freeze stdout before separately invoking assess.
"""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, instruments


ROOT = Path("records/e208")
ORDER = Path("examples/e208/q3.json")
SELECTED = {
    "a":"1d6c50c640cae8888fca7cf0d56ab52f19d47449bb35b66ff082657e915466f6",
    "b":"1b5efcbd3032a473d14fbaa5af77cdc57efe96183dddd8426262d547a23f5020",
}


def expiry(source):
    # Arrivals admitted three days ago leave before today's allocation.
    # Keep both versions' own capacity, minimum, accumulator and daily output.
    loop = "    for day_signs in xs:\n"
    require(source.count(loop)==1, "unexpected intake loop")
    return source.replace(loop,loop+
                          "        if len(daily_signs) >= 3:\n"
                          "            current_rack -= daily_signs[-3]\n")


def connect(source, suffix):
    # This replaces the consumer's independent simulation, including a working
    # expiration loop in a. Retain each version's positive pickup collection.
    prefix,_,rest = source.partition("    rack_capacity = 6\n")
    require(rest and "    if not xs:\n        return []" in prefix, "unexpected consumer")
    code = prefix+"    intake = rack_intake(xs)\n    loads = []\n"
    if suffix=="a":
        return code+"""    for day in range(len(xs)):
        new_signs = xs[day]
        if new_signs > intake[day]:
            excess = new_signs - intake[day]
            loads.append(excess)
    return loads
"""
    # Keep the max, conditional and append. The same day's intake is the
    # amount to subtract from arrivals, even when the rack is not yet full.
    begin = rest.index("        if excess > 0:")
    end = rest.index("        # Update rack state",begin)
    return (code+"    for day, day_signs in enumerate(xs):\n"
            "        excess = max(0, day_signs - intake[day])\n"
            +rest[begin:end]+"    return loads\n")


def matrix():
    order = decode(read(ORDER))
    results = {}
    for suffix,pin in SELECTED.items():
        with ZipFile(ROOT/("baseunit"+suffix+".zip")) as z:
            require(decode(z.read("q3/input.json"))==order,"order drift")
            original = decode(z.read("q3/runs/job/g3.json"))["material"]["current"]
        require(version(original)==pin,"selected source drift")
        start = original.index("def courier_loads(xs):")
        intake,loads = original[:start],original[start:]
        for upstream,top in (("original",intake),("expiry",expiry(intake))):
            for downstream,bottom in (("original",loads),("connected",connect(loads,suffix))):
                code = top+bottom
                check = instruments.incident(order,code)
                trace = branching.trace(order,check)
                calls = trace["calls"]
                require(check["checked"]==8 and set(calls)=={"rack_intake","courier_loads"}
                        and all(r["result"]!="unobserved" for r in trace["conditions"]),
                        "incomplete public test")
                require(calls["rack_intake"]["uses"]==[] and calls["courier_loads"]["uses"]==
                        (["rack_intake"] if downstream=="connected" else []),"wiring drift")
                results["-".join((suffix,upstream,downstream))] = dict(
                    order=version(order),parent=pin,source=version(code),code=code,
                    public=trace["passed"],issue=check.get("failures",[]))
    return results


def assess(path,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    plans = decode(read(path))
    require(plans==matrix(),"public matrix drift")
    bank = snapshot(private/"e208/exam",decode(read(ROOT/"results.json"))["criteria"])
    cases = decode(bank["q3.exam.json"])
    order = decode(read(ORDER))
    passed = {}
    for label,row in plans.items():
        hits = outcomes(order,row["code"],cases)
        passed[label] = None if hits is None else len(hits)
    return dict(total=sum(map(len,cases.values())),passed=passed)


if __name__=="__main__":
    require(len(sys.argv) in (1,3),"expected no arguments or frozen matrix and private parent")
    sys.stdout.buffer.write(encode(matrix() if len(sys.argv)==1 else assess(*map(Path,sys.argv[1:]))))
