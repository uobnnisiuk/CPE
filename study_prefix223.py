"""Counterfactual process replay on known responses only. No acceptance or new inference."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from cpe.plant import Guard, Ledger, Plant, audit, decode, encode, read, require, save_new, version
from cpe.studio import runtime
from study_outcome import receipts
from study_workshop import ordered
from cpe.studio.lineage import Lineage


def assemble(order,mode,rows):
    device = runtime.adapter(mode)
    replay = runtime.Transcript(device.profile,rows,adapter=device)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        save_new(root/"input.json",encode(order))
        db = Ledger(Plant(root),"job")
        cell = runtime.Studio(Guard(db,runtime.Sources(root)),replay,mode)
        # Hold the component seed fixed even when removing the module-level call.
        cell.seed = rows[0]["details"]["seed"]
        stats = runtime.execute(cell,order)
        require(not replay.rows and stats["status"]=="Review","replay did not reach public gate")
        db.seal()
        audit(db.path)
        material = decode(read(db.path/"g3.json"))["material"]
        graph = Lineage(**material["trial_graph"])
        graph.check()
        workflow = [n["kind"] for n in ordered(graph)]
        steps = [dict(route=d["plan"]["route"],observed=d["screen"]["checked"],
                      passed=d["trace"]["passed"],selected=d["selected"])
                 for d in material["attempts"]]
        return dict(product=version(material["current"]),steps=steps,workflow=workflow,
                    costs={k:stats[k] for k in ("tools","calls","input_tokens","output_tokens")})


def compare():
    dest = Path("records/e222")
    order,_,calls = receipts(dest,"baseunita","q1")
    initial = dict(event="Inference",details=calls[0])
    name = order["api"][0]["name"]
    log = decode(read(dest/"early.json"))["models"][name]["base72B"]["call"]["events"]
    prediction, = [e for e in log if e["event"]=="Inference"]
    entries = dict(recover=assemble(order,"baseoracleprepa",[initial,prediction]),
                   reserved=assemble(order,"baseleadprepa",[prediction]))
    expected = decode(read(dest/"partition.json"))["products"][0]["implementation"]
    require(len({r["product"] for r in entries.values()}|{version(expected)})==1,"assembly drift")
    return entries


if __name__=="__main__":
    sys.stdout.buffer.write(encode(compare()))
