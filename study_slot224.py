"""Replay the reserved repair opportunity. Public transcripts only, no new inference."""
from pathlib import Path
import sys
from unittest.mock import patch

from cpe.plant import encode, require, version
from study_outcome import receipts
from study_prefix223 import assemble


def signature(call):
    return {k:call[k] for k in ("message","seed","maximum")} | {"text":call["response"]["text"]}


def compare():
    dest = Path("records/e224")
    result = {}
    for block in "ab":
        control = "baseunit"+block
        order,base,local = receipts(dest,control,"q1")
        known = {c["seed"]:signature(c) for c in local[1:]}
        for style in ("part","oracle","partprep","oracleprep"):
            mode = "base"+style+block
            other,product,calls = receipts(dest,mode,"q1")
            require(order==other and signature(calls[0])==signature(local[0]),"initial draft differs")
            require(calls[1]["seed"]==local[1]["seed"] and calls[1]["maximum"]==900,
                    "changed first slot")
            actual = []
            for c in calls[2:]:
                sig = signature(c)
                require(known.setdefault(c["seed"],sig)==sig,"response differs at same seed")
                actual.append(dict(seed=c["seed"],same_prompt=c["message"]==local[1]["message"],
                                   same_limit=c["maximum"]==local[1]["maximum"],
                                   text=version(c["response"]["text"])))
            rows = [dict(event="Inference",details=c) for c in [calls[0],*local[1:]]]
            with patch("cpe.studio.components.develop",return_value=None):
                recovered = assemble(order,mode,rows)
            require(recovered["product"]==version(base["current"]),"changed local result")
            result[mode] = dict(control=control,first_repair=local[1]["seed"],actual=actual,
                                same_product=product["current"]==base["current"],reserved=recovered)
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(compare()))
