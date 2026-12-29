"""Replay only the shared public prefix. Never invent a response to a changed request."""
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import sys

from cpe.plant import encode, require, version
from cpe.studio import instruments, workshop
from cpe.studio.runtime import allocation, OPERATING
from study_coverage212 import ERAS
from study_outcome import receipts


class Diverged(Exception):
    pass


def replay(era,key,suffix,style):
    order,book,calls = receipts(Path(f"records/e{era}"),"baseunit"+suffix,key)
    arm = "base"+style+suffix
    size,policy,seed = OPERATING[arm]
    meter = Counter()
    cell = SimpleNamespace(style=policy,mode="isolateunit",inference_limits=allocation(arm),totals=meter)
    attempts = book["attempts"]

    def infer(node,role,message,maximum):
        i = meter["calls"]
        require(i<len(calls) and role=="L1" and calls[i]["seed"]==seed+i,"unmatched call")
        call = calls[i]
        if (node,message,maximum)!=(call["node"],call["message"],call["maximum"]):
            raise Diverged(dict(kind="select" if node=="connect" else "write",
                                message=version(message),maximum=maximum))
        response = call["response"]
        meter.update(calls=1,input_tokens=response["input"],output_tokens=response["output"])
        return response["text"]

    def exercise(text):
        i = meter["tools"]
        if i==meter["calls"]:
            reason = ("trim" if attempts[i-1]["screen"]["errors"]==["ValueError unused helper"]
                      else "reduction")
            check = instruments.incident(order,text)
            raise Diverged(dict(kind=reason,product=version(text),public=check["verdict"]))
        trial = attempts[i]
        require(trial["text"]==text and trial["calls"]==meter["calls"],"different baseline")
        meter.update(tools=1)
        return trial["screen"]

    try:
        out = workshop.run(cell,order,infer,None,exercise)
        require(out["current"]==book["current"] and len(calls)==meter["calls"] and
                len(attempts)==meter["tools"],"different ending")
        result = dict(kind="unchanged",terminal=out["terminal"])
    except Diverged as exc:
        require(style=="adapt","different baseline request")
        result, = exc.args
    return dict(**result,shared=dict(meter))


def report():
    rows = {}
    for era,n in ERAS.items():
        for i in range(1,n+1):
            for suffix in ("a","b"):
                key = f"q{i}"
                replay(era,key,suffix,"unit")
                rows[f"e{era}-{key}-{suffix}"] = replay(era,key,suffix,"adapt")
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
