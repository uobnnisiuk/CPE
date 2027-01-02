"""Analyst contrasts on sealed material only. No execution outside the existing isolated judge."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import linked_worker,salvage
from studio_evidence import snapshot
from study_movement153 import outcomes
from study_outcome import receipts
from study_scope278 import controls
from study_start280 import ROOT,schedule


def replace(text,old,new):
    require(text.count(old)==1,"different source")
    return text.replace(old,new)


def contrasts(tag,d):
    # One historical version per diagnosis. Never invoked as a production tool.
    t = d["text"]
    require(salvage.observed(d),"not observable")
    if tag.startswith("e259"):
        # Is the second calculation missing heights or an edge rule?
        prefix,rest = t.split("    heights = []\n")
        middle,suffix = rest.split("    total_tape = 0")
        connected = prefix+"    heights = cut_heights(xs)\n"
        own = prefix+"    heights = []\n"+middle
        use = """    length = 0
    previous = 0
    for height in heights:
        length += abs(height - previous)
        if height > 0:
            length += 1
        previous = height
    return length + previous
"""
        return dict(own=t,connect=connected+"    total_tape = 0"+suffix,
                    count=own+use,both=connected+use),[["1"],["3"],["102"]]
    if tag.startswith("e265"):
        revised = replace(t,"total_boxes < best_l + s","total_boxes < best_total")
        revised = replace(revised,"                    best_l = l",
                        "                    best_total = total_boxes\n                    best_l = l")
        return dict(initial=t,retain=revised),[[3],[15],[3,15]]
    if tag=="e267-q2-71":
        return dict(initial=t,**controls("e267",t)),[["A9"],["A76"],["A9","A76"]]
    if tag=="e267-q2-83":
        # In the over-limit branch total is now the minimum, not the original
        # sum of non-aces. A single raised ace is the most a hand can afford.
        use = replace(t,"            result.append(total)",
                  "            result.append(total + 10 if aces and total <= 11 else total)")
        return dict(initial=t,decide=use),[["AA8"],["TTT"],["AA8","TTT"]]
    require(tag=="e279-q2-71","unexpected case")
    value = replace(t,"    for num in xs:","""    seen = []
    for num in xs:
        if num in seen:
            continue
        seen.append(num)""")
    return dict(initial=t,prior=value),[[12,12],[12,21],[11,11]]


def hits(o,variants,tests):
    names = [a["name"] for a in o["api"]]
    boundary = len(tests[names[0]])
    first = None
    result = {}
    for label,t in variants.items():
        present = outcomes(o,t,tests)
        require(present is not None,"incomplete check")
        if first is None:
            first = present
        left = sum(i<=boundary for i in present)
        result[label] = dict(text=version(t),passed=[left,len(present)-left],
                             lost=len(first-present),gained=len(present-first))
    return result


def study(private=None):
    output = {}
    if private:
        pinned = decode(read(ROOT/"scope.json"))
    for tag,root,key,base,modes in schedule():
        if tag=="e279-q1-71":  # Covered separately by E279.
            continue
        if tag.startswith("e259"):
            mode, = modes
            o,b,_ = receipts(ROOT/tag/mode,mode,key)
            d = b["attempts"][-1]
            require(not d["trace"]["calls"]["tape_length"]["uses"],"already connected")
        else:
            o,b,_ = receipts(root,base,key)
            d = b["attempts"][0]
        variants,probes = contrasts(tag,d)
        if private:
            require({k:version(t) for k,t in variants.items()}==
                    {k:v["text"] for k,v in pinned[tag]["public"].items()},"changed contrast")
            pins = decode(read(root/"results.json"))["criteria"]
            exam = decode(snapshot(private/root.name/"exam",pins)[key+".exam.json"])
            output[tag] = hits(o,variants,exam)
        else:
            cases = {a["name"]:a["tests"] for a in o["api"]}
            rows = hits(o,variants,cases)
            obs = {k:linked_worker.sample(t,dict(names=list(cases),probes=probes))
                   for k,t in variants.items()}
            require(all(obs.values()),"missing samples")
            output[tag] = dict(public=rows,inputs=probes,actual=obs)
    return output


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(*map(Path,sys.argv[1:]))))
