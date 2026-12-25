"""Private, offline component checks. No result of this test enters the production graph."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require
from cpe.generative.equipment import inspect, passes
from studio_evidence import snapshot


def assess(base,exam):
    result = decode(read(base/"results.json"))
    cases = snapshot(exam,result["criteria"])
    outcomes = {}
    for mode,cohort in result["arms"].items():
        if mode=="module":
            continue
        archive = base/(mode+".zip")
        require(digest(read(archive))==result["archives"][mode],"changed archive")
        with ZipFile(archive) as z:
            by_name = outcomes[mode] = {}
            for key,row in cohort.items():
                order = decode(z.read(key+"/input.json"))
                hidden = decode(cases[key+".exam.json"])
                data = decode(z.read(key+"/runs/job/g3.json"))["material"]
                if not data:
                    continue
                parts = data["trial_graph"]["nodes"]
                series,cache = [],{}
                for step in data["attempts"]:
                    scores = {}
                    for entry in order["api"]:
                        name = entry["name"]
                        link = step["parts"][name]
                        item = parts[link]["value"]
                        require(name==item["name"],"wrong function")
                        if link not in cache:
                            specs = [dict(name=name,args=["xs"],uses=[],
                                          tests=entry["tests"]+hidden[name])]
                            verdict = inspect(item["text"],specs)
                            cache[link] = ("Pass" if passes(verdict,specs) else
                                           "Fail" if verdict.get("verdict")=="Fail" else "Inconclusive")
                        scores[name] = cache[link]
                    series.append(dict(outcomes=scores,full_pass=row["grades"]["trial"+str(step["number"])]["passed"]))
                by_name[key] = series
    return outcomes


if __name__=="__main__":
    sys.stdout.buffer.write(encode(assess(*map(Path,sys.argv[1:]))))
