"""Known carousel, post-QA support. Change time scale without rewriting either calculation."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, instruments, linked_worker

ROOT = Path("records/e206")
# Research intervention, not a generated product. Each inner log is itself
# legal. Its first command recreates the previous position from tray 1.
ADAPTER = """def bell_commands(xs):
    positions = tray_log(xs)
    result = []
    prev = 1
    for i, command in enumerate(xs):
        clicks = [prev - 1]
        if command > 0:
            clicks = clicks + [1] * command
        elif command < 0:
            clicks = clicks + [-1] * (-command)
        if part_1(clicks):
            result.append(i + 1)
        prev = positions[i]
    return result
"""


def probe():
    order = decode(read(Path("examples/e206/q1.json")))
    raw = decode(read(ROOT/"consumer.json"))
    names = ["tray_log","bell_commands"]
    inputs = [[p-1,c] for p in range(1,9) for c in range(-7,8)]
    # The first command (0..7) cannot cross the boundary. The second
    # reaches every (starting tray, signed displacement) pair.
    expected = [dict(tray_log=[d+1,(d+c)%8+1],bell_commands=[2] if d+c>=8 else [])
                for d,c in inputs]
    results = {}
    for suffix in ("a","b"):
        row = raw["q1-"+suffix+"-bind"]
        original = row["product"]
        head = "def bell_commands(xs):"
        require(original.count(head)==1 and "part_1" not in original,"unexpected interface")
        linked = original.replace(head,"def part_1(xs):")+"\n"+ADAPTER
        for key,source in ((suffix,original),(suffix+"-steps",linked)):
            check = instruments.incident(order,source)
            trace = branching.trace(order,check)
            require(check["checked"]==8 and (source!=original or check==row["public"]),
                    "public replay drift")
            hits = {k:0 for k in names}
            for start in range(0,len(inputs),6):
                seen = linked_worker.sample(source,dict(names=names,probes=inputs[start:start+6]))
                require(seen is not None and len(seen)==6,"observation failed")
                for got,want in zip(seen,expected[start:start+6],strict=True):
                    for name in names:
                        hits[name] += int(encode(got[name])==encode(want[name]))
            results[key] = dict(code=source,product=version(source),public=trace["passed"],
                                pairs=len(inputs),matched=hits)
    return results


def assess(path,private):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    samples = decode(read(path))
    require(samples==probe(),"intervention drift")
    bank = snapshot(private/"e206/exam",decode(read(ROOT/"results.json"))["criteria"])
    cases = decode(bank["q1.exam.json"])
    order = decode(read(Path("examples/e206/q1.json")))
    hits = {key:outcomes(order,d["code"],cases) for key,d in samples.items()}
    return {key:len(v) if v is not None else None for key,v in hits.items()}


if __name__=="__main__":
    sys.stdout.buffer.write(encode(assess(*map(Path,sys.argv[1:])) if len(sys.argv)>1 else probe()))
