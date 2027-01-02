"""Researcher-assisted E275 follow-up only, after closure. No production imports this."""
from pathlib import Path
import sys

from cpe.plant import encode,require,version
from cpe.studio import blocks,branching,linked_worker,mapchain,salvage
from study_outcome import receipts


def diagnose():
    mode = "basejointdutya"
    order,book,_ = receipts(Path("records/e276/e275",mode),mode,"q2")
    recovered, = [d for d in book["attempts"] if d["plan"]["route"]=="reclaim"]
    require(salvage.observed(recovered),"no measurable recovery")
    position,count = order["api"]
    actual = [blocks.existing(a["tests"],a["name"],recovered["trace"]) for a in order["api"]]
    points = []
    for j,(p,c) in enumerate(zip(position["tests"],count["tests"],strict=True)):
        require(p["args"]==c["args"],"different histories")
        for i,(x,y) in enumerate(zip(p["expected"],c["expected"],strict=True)):
            points.append(dict(case=j+1,index=i+1,expected=[x,y],actual=[series[j][i] for series in actual]))
    collision = mapchain.conflict([v["expected"][0] for v in points],[v["expected"][1] for v in points])
    # Two legal prefixes taken from public checks. The coach reports at 10 m
    # in both, approaching opposite ends. Another 12 m reaches a wall only
    # from the second history (40+12). Derivation and unit choice are assisted.
    specs = []
    for api,answers in ((position,([10,22],[10,2])),(count,([0,0],[1,1]))):
        specs.append(dict(name=api["name"],args=["xs"],uses=[],tests=[
            dict(args=[[prefix,12]],expected=y) for prefix,y in zip((10,40),answers)]))
    screen = linked_worker.inspect(recovered["text"],specs,observe=True)
    require(screen["checked"]==4,"incomplete diagnostic")
    trace = branching.trace(dict(order,api=specs),screen)
    return dict(source=version(recovered["text"]),original=[points[i-1] for i in collision],
                measurements=specs,actual=[blocks.existing(s["tests"],s["name"],trace) for s in specs])


if __name__=="__main__":
    sys.stdout.buffer.write(encode(diagnose()))
