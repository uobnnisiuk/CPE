"""Known counterfactuals. Only public calls and products determine the observation."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from cpe.studio import crosscheck, fragments, resolution
from study_outcome import receipts
from study_recovery230 import evaluate


def study():
    root = Path("records/e230")
    older = decode(read(root/"recovery.json"))
    originals = {}
    for b in "ab":
        order,book,_ = receipts(root,"basealone"+b,"q1")
        for d,prior in zip(book["attempts"],older[b+"-first"],strict=True):
            text = fragments.first(order,d["text"],d["screen"])
            require(text and version(text)==prior["product"], "extraction changed")
            item = evaluate(order,text)
            require(item["trace"]["passed"]==prior["public"], "different exercise")
            originals[b,d["number"]] = item
    results = {}
    for key,v in decode(read(root/"continuation.json")).items():
        base = originals[key[0],3]
        require(version(base["text"])==v["base"],"not a common baseline")
        proposal = evaluate(order,v["call"]["product"])
        require(proposal["trace"]["passed"]==v["public"],"changed proposal")
        result = resolution.compare(order,base,proposal,crosscheck.sample)
        results[key] = dict(base=v["base"],product=version(proposal["text"]),comparison=result)
    return dict(salvaged=len(originals),results=results)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
