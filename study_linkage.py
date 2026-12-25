"""Post-production coverage only. Never count an unobserved case as a regression."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import linked_worker, scaffold
from studio_evidence import snapshot


def inspect(order, tests, text):
    specs, index = [], []
    for entry in order["api"]:
        k = entry["name"]
        cases = entry["tests"]+tests[k]
        specs.append(dict(name=k,args=["xs"],uses=[],tests=cases))
        index.extend((k,i,i>=len(entry["tests"])) for i in range(len(cases)))
    result = linked_worker.inspect(text,specs,observe=True)
    witnessed = scaffold.witnessed(dict(tests=index),result)
    passed = {index[i-1] for i in witnessed}
    failed = {index[i-1] for i,_ in result.get("failures",[])}
    require(not passed & failed,"contradictory test")
    return result["verdict"], set(index), passed, failed


def study(root, exam):
    records = decode(read(root/"results.json"))
    hidden = snapshot(exam,records["criteria"])
    rows = {}
    for mode,cohort in records["arms"].items():
        archive = root/(mode+".zip")
        require(digest(read(archive))==records["archives"][mode],"wrong archive")
        rows[mode] = {}
        with ZipFile(archive) as z:
            for key, report in cohort.items():
                order = decode(z.read(key+"/input.json"))
                tests = decode(hidden[key+".exam.json"])
                data = decode(z.read(key+"/runs/job/g3.json"))["material"]
                kept, series = set(), []
                for row in (data or {}).get("attempts",[]):
                    grade = report["grades"]["trial"+str(row["number"])]
                    require(digest(row["text"].encode())==grade["product"],"wrong draft")
                    verdict, cases, passed, failed = inspect(order,tests,row["text"])
                    require((verdict=="Pass")==grade["passed"],"independent assessment changed")
                    counts = {}
                    for label, private in (("public",False),("held",True)):
                        pool = {i for i in cases if i[2]==private}
                        counts[label] = dict(total=len(pool), passed=len(pool & passed),failed=len(pool & failed),
                                             unknown=len(pool-passed-failed),new=len(pool & (passed-kept)),
                                             regression=len(pool & kept & failed),unobserved=len(pool & kept-passed-failed))
                    counts["complete"] = sorted(k for k in tests if all(i in passed for i in cases if i[0]==k))
                    if row["number"]==row["selected"]:
                        kept = passed
                    series.append(counts)
                rows[mode][key] = series
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(*map(Path,sys.argv[1:]))))
