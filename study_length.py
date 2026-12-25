"""E83 paired generation limit audit after replaying each producing version."""
from pathlib import Path
from zipfile import ZipFile
import sys

from cpe.plant import decode, encode, require, version
from study_discovery import inspect
from study_freedom import summarize


def capture(era,mode):
    root = Path("records",era)
    key = "repeat"
    results = decode((root/"results.json").read_bytes())
    grades = results["arms"][mode][key]["grades"]
    status = summarize(root)["orders"][key][mode]
    with ZipFile(root/(mode+".zip")) as z:
        row = inspect(z,key,status,grades,{})
        raw = z.read(key+"/input.json")
        events = list(map(decode,z.read(key+"/runs/job/events.jsonl").splitlines()))
    calls = [e["details"] for e in events if e["event"]=="Inference"]
    probes = [e["details"]["result"] for e in events if e["event"]=="Tool"
              and e["details"]["device"]=="prototype/1"]
    generators = [r for r in calls if r["node"]=="prototype"]
    require(len(calls)>=3 and [r["node"] for r in calls[:3]]==["draft","scope","prototype"]
            and len(probes)==len(generators),"different sequence")
    common = dict(order=version(decode(raw)),exam=results["criteria"]["repeat.exam.md"],
                  prefix=[version([r[k] for k in ("seed","message","maximum","response")]) for r in calls[:2]],
                  request=version([calls[2][k] for k in ("seed","message","device")]))
    row["experiments"] = [dict(ceiling=c["maximum"],generated=c["response"]["output"],
                              at_limit=c["response"]["limit"],chars=len(c["response"]["text"]),
                              runs=r["runs"],state=r["status"],payload=r.get("payload"),
                              error=r.get("calculation",{}).get("error"))
                          for c,r in zip(generators,probes)]
    return common, row, calls[2]["response"]["text"]


def compare():
    old,a,x = capture("e81","discover")
    new,b,y = capture("e83","longtrial")
    return dict(before=a,after=b,common=old,matched=old==new,old_text_prefix=y.startswith(x),
                extended=len(y)>len(x),extra_characters=len(y)-len(x))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(compare()))
