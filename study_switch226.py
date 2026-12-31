"""Post-run only. Replay a fixed handoff, then E204, using prior responses only."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cpe.plant import Guard, Ledger, Plant, audit, decode, encode, read, require, save_new, version
from cpe.studio import construct, runtime
from cpe.studio.lineage import Lineage
from study_outcome import receipts
from study_workshop import ordered


def plateau(book):
    for draft in book["attempts"]:
        if draft["plan"]["route"]=="isolateunit" and draft["plan"]["target"]!="all":
            if draft["selected"]!=draft["number"] or not draft["added"]:
                return draft["calls"]


def pathway(order,block,calls,cut,products):
    # Reuse the existing isolateunit + salvage arm. There is no live generator.
    mode = "basejoin"+block
    device = runtime.adapter(mode)
    tape = runtime.Transcript(device.profile,[dict(event="Inference",details=c) for c in calls],
                              adapter=device)
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        save_new(folder/"input.json",encode(order))
        log = Ledger(Plant(folder),"job")
        cell = runtime.Studio(Guard(log,runtime.Sources(folder)),tape,mode)
        original = construct.frontier

        def target(o,d):
            if cut is not None and cell.totals["calls"]>=cut:
                return None
            return original(o,d)

        with patch.object(construct,"frontier",target):
            costs = runtime.execute(cell,order)
        log.seal()
        audit(log.path)
        book = decode(read(log.path/"g3.json"))["material"]
        if not book and not tape.rows and len(calls)<cell.inference_limits["calls"]:
            return dict(status="missing recorded continuation")
        require(book and (not tape.rows or costs["status"]=="Review"),"divergent transcript")
        graph = Lineage(**book["trial_graph"])
        graph.check()
        rows = []
        for d in book["attempts"]:
            ref = version(d["text"])
            products[ref] = d["text"]
            rows.append(dict(source=ref,plan=d["plan"],public=d["trace"]["passed"],
                             selected=d["selected"],call=d["calls"]))
        base = [r for r in rows if r["plan"]["route"]!="salvage"]
        return dict(status=costs["status"],steps=rows,
                    inputs=[n["value"] for n in ordered(graph) if n["kind"]=="salvage"],
                    before=rows[base[-1]["selected"]-1]["source"],
                    final=rows[rows[-1]["selected"]-1]["source"],
                    costs={k:costs[k] for k in ("calls","input_tokens","output_tokens","tools")})


def compare(root):
    result,products = {},{}
    for b in "ab":
        order,book,calls = receipts(root,"baseunit"+b,"q1")
        same,_,other = receipts(root,"basealone"+b,"q1")
        require(order==same,"order drift")
        if not book:
            result[b] = dict(status="no material")
            continue
        cut = plateau(book)
        unit = pathway(order,b,calls,None,products)
        require(unit["before"]==version(book["current"]),"not an unchanged control")
        row = result[b] = dict(cut=cut,unit=unit,switch=None)
        if cut is None or cut>=len(calls):
            row["status"] = "no opportunity"
            continue
        if cut>=len(other):
            row["status"] = "missing recorded continuation"
            continue
        switched = pathway(order,b,calls[:cut]+other[cut:],cut,products)
        row["switch"] = switched
        row["status"] = switched["status"]
        if "steps" in switched:
            prefix = [s for s in unit["steps"] if s["call"]<=cut]
            require(switched["steps"][:len(prefix)]==prefix,"changed prefix")
    return dict(blocks=result,products=products)


def assess(root,data,exam):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    require(read(root/"switch.json")==encode(data),"plans not frozen")
    tests = decode(snapshot(exam,decode(read(root/"results.json"))["criteria"])["q1.exam.json"])
    order,_,_ = receipts(root,"baseunita","q1")
    grades = {}
    for ref,source in data["products"].items():
        hits = outcomes(order,source,tests)
        grades[ref] = None if hits is None else len(hits)
    return grades


if __name__=="__main__":
    root,*rest = map(Path,sys.argv[1:])
    data = compare(root)
    sys.stdout.buffer.write(encode(assess(root,data,rest[0]) if rest else data))
