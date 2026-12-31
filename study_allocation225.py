"""Known jobs. Replay only exact messages, seeds and limits through the installed cell."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from cpe.plant import Guard, Ledger, Plant, audit, decode, encode, read, require, save_new, version
from cpe.studio import runtime
from cpe.studio.lineage import Lineage
from study_outcome import receipts
from study_prefix223 import assemble
from study_workshop import ordered


def replay(mode,row):
    raw = read(Path("examples/e222/q1.json"))
    device = runtime.adapter(mode)
    events = row["events"]
    tape = runtime.Transcript(device.profile,events,adapter=device)
    with TemporaryDirectory() as temp:
        p = Path(temp)
        save_new(p/"input.json",raw)
        log = Ledger(Plant(p),"job")
        cell = runtime.Studio(Guard(log,runtime.Sources(p)),tape,mode)
        stats = runtime.execute(cell,decode(raw),events)
        log.seal()
        audit(log.path)
        book = decode(read(log.path/"g3.json"))["material"]
        require(stats==row["stats"] and not tape.rows and row["material"]==version(book)
                and row["wall_ns"]>=stats["inference_ns"],"known run drift")
        return book


def collect(root,mode):
    path = root/mode/"runs/job"
    audit(path)
    row = decode(read(root/(mode+".json")))
    row["material"] = version(decode(read(path/"g3.json"))["material"])
    row["events"] = [e for e in map(decode,read(path/"events.jsonl").splitlines())
                     if e["event"] in ("Inference","Tool")]
    return row


def compare(root,prior=None,exam=None):
    if exam:
        from studio_evidence import snapshot
        from study_movement153 import outcomes
        criteria = decode(read(Path("records/e222/results.json")))["criteria"]
        tests = decode(snapshot(exam,criteria)["q1.exam.json"])
    rows,grades = {},{}
    for block in "ab":
        mode = "baseallocate"+block
        control = "baseunit"+block
        row = collect(root,mode) if prior is None else dict(prior[mode])
        book = replay(mode,row)
        graph = Lineage(**book["trial_graph"])
        graph.check()
        order,old,baseline = receipts(Path("records/e222"),control,"q1")
        calls = [e["details"] for e in row["events"] if e["event"]=="Inference"]
        require(old["first"]==book["first"] and calls[0]["message"]==baseline[0]["message"]
                and calls[0]["seed"]==baseline[0]["seed"],"different start")
        row["steps"] = []
        scores = []
        for d in book["attempts"]:
            row["steps"].append(dict(draft=d["number"],selected=d["selected"],calls=d["calls"],
                            plan=d["plan"],passed=d["trace"]["passed"],repeat=d["repeat"],
                            layout=bool(d["units"]),product=version(d["text"])))
            if exam:
                hits = outcomes(order,d["text"],tests)
                scores.append(None if hits is None else len(hits))
        row["actions"] = [n["value"] for n in ordered(graph) if n["kind"] in
                          ("repair-facts","piece-result","composition","trimming")]
        order,book224,calls224 = receipts(Path("records/e224"),control,"q1")
        row["preserved"] = assemble(order,mode,[dict(event="Inference",details=c) for c in calls224])
        require(row["preserved"]["product"]==version(book224["current"]),"lost local opportunity")
        rows[mode] = row
        if exam:
            grades[mode] = dict(trials=scores,retained=scores[row["steps"][-1]["selected"]-1])
    require(prior is None or encode(prior)==encode(rows),"summary drift")
    return grades if exam else rows


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    require(action in ("collect","check","assess"),"action")
    data = None if action=="collect" else decode(read(Path(path)))
    require(action=="collect" or type(data) is dict,"missing data")
    result = compare(Path(path),data,Path(args[0]) if action=="assess" else None)
    sys.stdout.buffer.write(encode(result))
