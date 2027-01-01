"""Before release, test the known policy with exact requests only. Never dispatch."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode,digest,encode,read,require,version
from cpe.studio import runtime
from study_preservation229 import describe,replay,receipts


def study(private=None):
    rows = {}
    known = decode(read(Path("records/e264/known.json")))
    for era in ("e238","e255","e257","e259","e261","e263"):
        root = Path("records")/era
        data = decode(read(root/"results.json"))
        for b in "ab":
            method = ("basealone" if era=="e238" else "basepairwork")+b
            mode = "baseobserve"+b
            for key,grade in data["arms"][method].items():
                if not ((era!="e238" and grade["file"]) or (era,key) in (("e238","q2"),("e263","q1"))):
                    continue
                o,m,calls = receipts(root,method,key)
                raw = read(Path("examples")/era/(key+".json"))
                path = root/(method+".zip")
                require(digest(read(path))==data["archives"][method] and decode(raw)==o,"artifact drift")
                with ZipFile(path) as z:
                    obj = decode(z.read(key+"/runs/job/objective.json"))
                require(obj["limits"]==runtime.allocation(mode) and
                        obj["seed"]==runtime.OPERATING[mode][2] and
                        obj["installation"]==runtime.adapter(mode).profile,"incompatible station")
                replacement = None
                before = len(calls)
                if (era,key,b)==("e263","q1","a"):
                    diagnostic = known["e263a"]["trial"]
                    event, = [e["details"] for e in diagnostic["events"] if e["event"]=="Inference"]
                    require(event["device"]==calls[0]["device"] and event["node"]=="diagnostic"
                            and event["state"]=="ok","equipment")
                    replacement = version(event)
                    calls = [calls[0],dict(event,node="retry",number=2)]
                book,detail = replay(raw,mode,calls)
                same = book["current"]==m["current"]
                if grade["file"]:
                    require(same and detail["status"]=="Review","lost a known delivery")
                label = "/".join([era,method,key])
                if private:
                    from studio_evidence import snapshot
                    from study_movement153 import outcomes
                    cases = decode(snapshot(private/era/"exam",data["criteria"])[key+".exam.json"])
                    hits = outcomes(o,book["current"],cases) if book["diagnostic"].get("layout") else None
                    rows[label] = len(hits) if hits is not None else None
                else:
                    rows[label] = dict(before=before,original=describe(m),same=same,
                        earlier_delivery=bool(grade["file"]),notice=replacement,
                        product=describe(book),details=detail,
                        routes=[d["plan"]["route"] for d in book["attempts"]])
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]) if sys.argv[1:] else None)))
