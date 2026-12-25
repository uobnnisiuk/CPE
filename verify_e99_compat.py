"""Exercise corrected research code on frozen model responses. No retrospective approval."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bench_playbook import cohort, extract
from cpe.plant import Guard, Ledger, Plant, audit, decode, digest, encode, read, require, save_new, version
from cpe.generative.llama import Local
from cpe.generative.witness import Transcript
from cpe.studio.runtime import Sources, Studio, execute, instruments


def run(job,raw,mode):
    def ledger(path,name):
        return decode(read(path/(name+".json")))
    original = ledger(job,"objective")
    require(original["mode"]==mode and original["installation"]==Local("q40").profile,"wrong device")
    events = list(map(decode,read(job/"events.jsonl").splitlines()))
    model = Transcript(original["installation"],events)
    with TemporaryDirectory() as tmp:
        room = Path(tmp)
        save_new(room/"input.json",raw)
        db = Ledger(Plant(room),"job")
        pins = Sources(room)
        cell = Studio(Guard(db,pins),model,mode)
        require(cell.inference_limits==original["limits"],"changed budget")
        stats = execute(cell,instruments.validate(decode(raw)),events)
        db.seal()
        audit(db.path)
        pins.check()
        require(not model.rows and stats==ledger(job,"summary"),"changed consumption or status")
        material = ledger(db.path,"g3")["material"]
        require(version(material)==version(ledger(job,"g3")["material"]),"changed work")
        def tools(items):
            return [{k:v for k,v in e["details"].items() if k!="elapsed_ns"}
                    for e in items if e["event"]=="Tool"]
        actual = list(map(decode,read(db.path/"events.jsonl").splitlines()))
        require(version(tools(actual))==version(tools(events)),"observation drift")
        return dict(material=version(material),tools=stats["tools"],responses=stats["calls"],
                    status=stats["status"])


def exercise(era):
    root = Path("records")/era
    result = decode(read(root/"results.json"))
    modes = decode(read(root/"campaign.json"))["modes"]
    _,orders = cohort(Path("examples")/era,modes)
    report = {}
    for mode in modes:
        blob = read(root/(mode+".zip"))
        require(digest(blob)==result["archives"][mode],"changed archive")
        with TemporaryDirectory() as tmp:
            room = Path(tmp)
            extract(blob,room,orders)
            runs = {}
            for key,raw in orders.items():
                job = room/key/"runs/job"
                audit(job)
                ticket = decode(read(room/(key+".json")))
                require(ticket["manifest"]==digest(read(job/"manifest.json"))
                        and read(room/key/"input.json")==raw,"changed receipt")
                runs[key] = run(job,raw,mode)
            report[mode] = runs
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(encode({era:exercise(era) for era in ("e97","e98","e99")}))
