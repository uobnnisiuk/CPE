"""Use a released repeatability table solely to schedule an experiment. No deployment."""
from contextlib import redirect_stdout
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import tables
from study_paths274 import MODES
from studio_evidence import check


def commission():
    evidence = {}
    for sub in ("", "allocated"):
        root = Path("records/e282")/sub
        with redirect_stdout(sys.stderr):
            check(Path("examples/e282")/sub, root)
        for mode, records in decode(read(root/"results.json"))["arms"].items():
            for key, record in records.items():
                if not record["file"]:
                    continue
                folder = root/"products"/mode/key/"runs/dispatch"
                data = read(folder/"table.csv")
                header, *lines = tables.parse(data.decode())
                require(header == ["route","stable_orders","calls"] and
                        len(lines) == len(MODES) and {r[0] for r in lines}==set(MODES), "coverage")
                ranks = {r:(int(n),-int(c)) for r,n,c in lines}
                best = [r for r in ranks if ranks[r]==max(ranks.values())]
                require(len(best)==1, "ambiguous priority")
                evidence[mode+"/"+key] = dict(route=best[0], table=digest(data),
                                              packet=digest(read(folder/"packet.json")))
    winners = {e["route"] for e in evidence.values()}
    require(len(winners)<=1, "conflicting evidence")
    lead = next(iter(winners), "retune")
    peer = "pairwork" if lead=="retune" else "retune"
    # Counterbalance which route starts first. Each receives two real starts.
    return dict(source="released study" if winners else "standing comparison", evidence=evidence,
                study=lead, comparator=peer,
                modes=["base"+r+s for s, routes in (("a",(lead,peer)),("b",(peer,lead))) for r in routes])


if __name__=="__main__":
    sys.stdout.buffer.write(encode(commission()))
