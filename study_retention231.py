"""Run the revised control until it asks for an unavailable response. No synthesis."""
from pathlib import Path
import sys
from unittest.mock import patch

from cpe.plant import decode, encode, read, require, version
from cpe.studio.fragments import first
from study_outcome import receipts
from study_preservation229 import Playback, replay


class Diverged(Exception):
    pass


def historical(raw, mode, calls):
    original = Playback.complete

    def check(self,role,node,message,maximum):
        remaining = self.model.rows
        if not remaining or (node,message)!=(remaining[0]["node"],remaining[0]["message"]):
            raise Diverged(dict(matched=len(calls)-len(remaining),next_node=node,
                                next_request=version(message),tools=self.totals["tools"]))
        return original(self,role,node,message,maximum)

    with patch.object(Playback,"complete",check):
        try:
            book,info = replay(raw,mode,calls)
        except Diverged as change:
            return change.args[0],None
    return dict(matched=len(info["matched"]),tools=info["costs"]["tools"],
                product=version(book["current"]),status=info["status"],
                proposals=[dict(step=d["number"],selected=d["selected"],call=d["calls"],
                                decision=d.get("comparison",{}).get("decision"),
                                route=d["plan"]["route"]) for d in book["attempts"]]),book["current"]


def study():
    selection = decode(read(Path("records/e231/visibility.json")))["rows"]
    rows,products = {},{}
    for name,report in selection.items():
        era,mode,key = name.split("/")
        if not mode.startswith("baseunit"):
            continue
        order,book,calls = receipts(Path("records")/era,mode,key)
        drafts = book["attempts"]
        protect = [p["step"] for p in report["pairs"] if p["comparison"]["decision"]=="protect"]
        recovery = [d["number"] for d in drafts if not drafts[d["selected"]-1]["units"]
                    and first(order,d["text"],d["screen"])]
        empty = [d["number"] for d in drafts if d["base"] and drafts[d["base"]-1]["units"]
                 and d["number"]==d["selected"] and not d["units"]]
        if not (protect or recovery or empty):
            continue
        row = rows[name] = dict(protect=protect,recovery=recovery,empty=empty,
                                prior=version(book["current"]),calls=len(calls),tools=decode(read(Path("records")/era/"results.json"))["arms"][mode][key]["usage"]["tools"])
        group = products[name] = dict(prior=book["current"])
        for style in ("watch","refocus"):
            result,body = historical(encode(order),"base"+style+mode[-1],calls)
            row[style] = result
            if body is not None:
                group[style] = body
    return rows,products


def score(products, exams):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    grades = {}
    for name,group in products.items():
        era,mode,key = name.split("/")
        root = Path("records")/era
        order = receipts(root,mode,key)[0]
        pins = decode(read(root/"results.json"))["criteria"]
        cases = decode(snapshot(exams/era/"exam",pins)[key+".exam.json"])
        scores = {k:outcomes(order,v,cases) for k,v in group.items()}
        base = scores["prior"]
        row = grades[name] = {}
        for k,v in scores.items():
            row[k] = dict(passed=None if v is None else len(v))
            if base is not None and v is not None:
                row[k].update(gained=len(v-base),lost=len(base-v))
    return grades


if __name__=="__main__":
    report,sources = study()
    if sys.argv[1:]:
        pin,exams = map(Path,sys.argv[1:])
        require(read(pin)==encode(report),"different historical continuation")
        report = score(sources,exams)
    sys.stdout.buffer.write(encode(report))
