"""Offline only. Compare sealed first attempts, including unavailable observations."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require
from cpe.studio.instruments import incident
from study_movement153 import outcomes
from study_outcome import receipts
from studio_evidence import snapshot


def study(rows,private):
    result = {}
    for key,entry in rows.items():
        era,seed = key.split("-")
        root = Path("records")/era
        test = snapshot(private/era/"exam",decode(read(root/"results.json"))["criteria"])
        tests = decode(test["q2.exam.json"])
        order = decode(read(Path("examples")/era/"q2.json"))
        def score(text):
            public = incident(order,text)
            passed = outcomes(order,text,tests)
            return dict(executable=passed is not None,passed=len(passed) if passed is not None else None,
                        public=public["checked"]-len(public.get("failures",[])) if passed is not None else None)
        pair = result[key] = dict(total=sum(map(len,tests.values())),fold=score(entry["call"]["product"]))
        for style in ("unit","prep"):
            request,data,calls = receipts(root,"base"+style+{"71":"a","83":"b"}[seed],"q2")
            require(request==order and calls[0]["seed"]==int(seed) and calls[0]["maximum"]==1600,"different inputs")
            pair[style] = score(data["attempts"][0]["text"])
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(decode(read(Path(sys.argv[1]))),Path(sys.argv[2]))))
