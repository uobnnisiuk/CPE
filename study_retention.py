"""After final acceptance only. Publish counts, never private fixtures or case identifiers."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.generative.equipment import inspect
from cpe.plant import decode, digest, encode, read, require
from cpe.studio.lineage import Lineage
from studio_evidence import snapshot
from study_prefix import cases


def transition(old,current,size):
    passed,failed = current
    require(not passed & failed and len(passed | failed)<=size,"overlapping outcomes")
    return dict(passed=len(passed),failed=len(failed),unknown=size-len(passed | failed),
                new_pass=len(passed-old),preserved=len(old & passed),regressed=len(old & failed),
                no_longer_observed=len(old-passed-failed))


def examine(z,key,hidden):
    job = key+"/runs/job/"
    data = decode(z.read(job+"g3.json"))["material"]
    if not data:
        return []
    order = decode(z.read(key+"/input.json"))
    graph = Lineage(data["trial_graph"]["nodes"])  # historical versions, no release authority
    cache = {}
    names = [a["name"] for a in order["api"]]
    require(set(names)==hidden.keys(),"coverage")
    size = sum(len(t) for t in hidden.values())

    def check(name,ref):
        if ref not in cache:
            part = graph.get(ref)
            require(part["kind"]=="part" and part["value"]["name"]==name,"component binding")
            spec = dict(name=name,args=["xs"],uses=[],tests=hidden[name])
            status = inspect(part["value"]["text"],[spec],observe=True)
            ids = [(name,i) for i in range(len(spec["tests"]))]
            cache[ref] = cases(ids,status)
        return cache[ref]

    def measure(parts):
        tests = [check(k,parts[k]) for k in names]
        return tuple(set().union(*group) for group in zip(*tests))

    def public(parts):
        return set().union(*(cases([(a["name"],i) for i in range(len(a["tests"]))],
                       graph.get(parts[a["name"]])["value"])[0] for a in order["api"]))

    series = []
    previous,shown = set(),set()
    for row in data["attempts"]:
        parts = row["parts"]
        current = measure(parts)
        active = public(row["checks"])
        report = dict(selected=transition(previous,current,size),public=len(active),
                      lost_public=len(shown-active))
        if "probes" in row:
            require(shown<=active,"public pass lost")
            proposed = dict(parts)
            for name,ref in row["probes"].items():
                test = graph.get(ref)["parents"][1]
                proposed[name], = graph.get(test)["parents"]
            result = measure(proposed)
            report.update(discarded=sum(parts[k]!=proposed[k] for k in names),
                          proposed=transition(previous,result,size),
                          extra_if_taken=len(result[0]-current[0]),
                          lost_if_taken=len(current[0]-result[0]))
        series.append(report)
        previous,shown = current[0],active
    return series


def study(root,exam):
    results = decode(read(root/"results.json"))
    bank = snapshot(exam,results["criteria"])
    out = {}
    for mode,cohort in results["arms"].items():
        archive = root/(mode+".zip")
        require(digest(read(archive))==results["archives"][mode],"archive mismatch")
        with ZipFile(archive) as z:
            out[mode] = {key:examine(z,key,decode(bank[key+".exam.json"])) for key in cohort}
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(*map(Path,sys.argv[1:]))))
