"""Replay only exact matches. Do not fill missing bookings with other drafts."""
from pathlib import Path
import sys
from zipfile import ZipFile
from cpe.plant import decode,digest,encode,read,require
from cpe.studio import runtime
from study_outcome import receipts
from cpe.studio.comparison import SELECTED
from study_routes240 import record


def report():
    root = Path("records")
    require(SELECTED==decode(read(root/"e242"/"trials.json"))["test_condition"],
            "deployment not bound to selection")
    # Post-seal audit only. No acceptance records enter IMP.
    for e,styles in [("e238",["reclaim"]),("e239",["reclaim"]),("e241",["reclaim","reframe"])]:
        for style in styles:
            for b in "ab":
                mode = "base"+style+b
                source = root/e/(mode+".zip")
                require(digest(read(source))==decode(read(root/e/"results.json"))["archives"][mode],
                        "changed control transcript")
                for q in (("q1","q2") if e=="e241" else ("q1",)):
                    with ZipFile(source) as archive:
                        obj = decode(archive.read(q+"/runs/job/objective.json"))
                    _,_,events = receipts(root/e,mode,q)
                    require(obj["installation"]==runtime.adapter(mode).profile
                            and obj["limits"]==runtime.allocation(mode)
                            and obj["seed"]==runtime.OPERATING[mode][2]
                            and all(row["seed"]==obj["seed"]+i and row["state"]=="ok"
                                    and row["node"]==("retry" if i else "draft")
                                    for i,row in enumerate(events)),"changed commissioning context")
    return {f"{e}/{q}/{b}/{style}":record(root/e,q,b,style)
            for e,q in [("e213","q1"),("e224","q1"),("e234","q1"),("e236","q2"),
                        ("e241","q1"),("e241","q2")]
            for style in ("pivotwork","tuned","combined") for b in "ab"}


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report()))
