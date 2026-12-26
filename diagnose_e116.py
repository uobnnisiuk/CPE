"""Offline repeatability study. No authorization, score changes or test data export."""
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import time
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import linked_worker
from exam_studio import evaluate
from studio_evidence import snapshot


def first_case(order, source):
    """Keep the judge's sandbox, timeout and CPU/memory envelope; record its exit."""
    specs = [dict(name=e["name"], args=["xs"], uses=[], tests=e["tests"][:1])
             for e in order["api"]]
    request = encode(dict(source=source, functions=specs, observe=False))
    child = Path(linked_worker.__file__).resolve()
    started = time.monotonic_ns()
    try:
        proc = subprocess.run([sys.executable, "-I", "-S", "-B", child],
                              cwd="/", env={}, close_fds=True, timeout=3,
                              input=request, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return dict(timeout=True, ns=time.monotonic_ns()-started)
    row = dict(returncode=proc.returncode, ns=time.monotonic_ns()-started)
    if proc.returncode == 0:
        answer = decode(proc.stdout)
        row.update(verdict=answer["verdict"], checked=answer["checked"],
                   memory_error=any("raised=MemoryError" in e for e in answer["errors"]))
    return row


def main(exam=None):
    path = Path("records/e116")
    raw = read(path/"results.json")
    results = decode(raw)
    private = snapshot(exam, results["criteria"]) if exam else None
    rows, sources = [], {}
    for mode, orders in results["arms"].items():
        blob = read(path/(mode+".zip"))
        require(digest(blob)==results["archives"][mode], "archive")
        with ZipFile(BytesIO(blob)) as z:
            for key, record in orders.items():
                data = z.read(key+"/input.json")
                require(data==read(Path("examples/e116")/(key+".json")), "order")
                order = decode(data)
                for t in decode(z.read(key+"/runs/job/g3.json"))["material"]["attempts"]:
                    text = t["text"]
                    number = t["number"]
                    receipt = record["grades"]["trial"+str(number)]
                    require(receipt["product"]==digest(text.encode()), "product")
                    if number==1:
                        sources.setdefault((key,receipt["product"]), (order,text))
                    if private is not None:
                        tests = decode(private[key+".exam.json"])
                        attempts = [evaluate(order,text,tests) for _ in range(3)]
                        rows.append(dict(mode=mode, number=number, original=receipt["technical"],
                                         repeats=attempts, exact=all(r==receipt["technical"]
                                                                    for r in attempts),
                                         same_accept=all((r["verdict"]=="Pass")==receipt["passed"]
                                                         for r in attempts)))
    require(len(sources)==1, "initial mismatch")
    fixture, = sources.values()
    report = dict(grades=digest(raw), initial=next(iter(sources))[1],
                  public_probe=[first_case(*fixture) for _ in range(6)], private_repeats=rows)
    sys.stdout.buffer.write(encode(report))
    return int(any(not r["exact"] or not r["same_accept"] for r in rows))


if __name__=="__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv)==2 else None))
