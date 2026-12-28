"""E178 offline comparison of fixed Z3 startup, solver and library settings.

Only sealed public E177 stimuli and synthetic controls. No inference or grading.
By default rerun the installed engine. Optional --wheel accepts one pinned
official Linux artifact without installing it or changing the parent process.
"""
import argparse
from hashlib import sha256
from io import BytesIO
from itertools import permutations
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from cpe.plant import decode, encode, read, require, version
from cpe.studio import alternate178, smt, smt_worker
from cpe.studio.lineage import Lineage
from study_outcome import receipts
from study_translation177 import use
from study_workshop import ordered

ROOT = Path("records/e177")
WHEEL = "z3_solver-5.5.0.0-py3-none-manylinux_2_27_x86_64.whl"
ARCHIVE = "fd14a8733748c4e5a6f8aa458ab592753436c97ee0900a17bcfd6f618bc7d060"
BINARY = "74541024aa7bf6c883d5ea5881e441679adef8fae60ea7665ce53bf922009373"


def cases():
    # Pin each source to the E177 order experiment, including repeated attempts.
    prior = decode(read(ROOT/"order.json"))
    row = decode(read(ROOT/"plot.json"))["basetrans"]["math"]
    call, = [e["details"] for e in row["events"] if e["event"]=="Inference"]
    decl = "".join(f"(declare-const {k} Int)\n" for k in ("ne", "se", "sw", "nw"))
    raw = call["message"]["start"] + call["response"]["text"]
    require(version(decl+raw)==prior["basetrans"]["formula"], "changed assisted source")
    lines = raw.splitlines()
    require(len(lines)==7 and "\n".join(lines)==raw, "expected seven assertions")
    groups = dict(bounds=lines[:1], size=lines[1:5], closure=lines[5:])
    for order in permutations(groups):
        source = decl+"\n".join(line for name in order for line in groups[name])
        require(source.count("(assert")==7, "expected seven assertions")
        yield "assisted4B_"+"_".join(order), source
    _, data, _ = receipts(ROOT, "midtrans", "f2")
    formulas = [n["value"]["source"] for n in ordered(Lineage(**data["trial_graph"]))
                if n["kind"]=="formulation"]
    for i, (src, expected) in enumerate(zip(formulas,prior["original_midtrans"],strict=True), 1):
        require(version(src)==expected["formula"], "changed original source")
        yield "original8B_"+str(i), src
    yield "control_unique", "(declare-const x Int)(assert (= x 3))"
    yield "control_unsat", "(declare-const x Int)(assert (= x 2))(assert (= x 3))"
    yield "control_nonlinear", "(declare-const x Int)(assert (= (* x x) 1))"


def observe(source, engine, env):
    # Capture child exit separately, which the production tool intentionally hides.
    payload = source.encode()
    require(len(payload)<=smt.MAX_BYTES and b"<|" not in payload and b"\0" not in payload,
            "invalid probe")
    proc = subprocess.run([sys.executable,"-I","-S","-B",smt_worker.__file__,engine],
                          cwd="/", env=env, close_fds=True, timeout=3, input=payload,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if proc.returncode:
        return dict(status="unavailable", exit=proc.returncode)
    require(len(proc.stdout)<=smt.MAX_BYTES and b"<|" not in proc.stdout, "bad response")
    result = decode(proc.stdout)
    if env:
        require(result["engine"]=="Z3 5.5.0.0", "wrong diagnostic library")
    return result


def study(env):
    result = {}
    for key, source in cases():
        row = result[key] = dict(formula=version(source))
        for engine in ("default", "simple", "warm-simple"):
            answer = row[engine] = observe(source, engine, env)
            if not env and engine=="warm-simple":
                require(answer==alternate178.run(source), "different alternate replay")
            if not key.startswith("control") and answer["status"]=="sat":
                # Replay actual motions from the original brief, independent of the
                # candidate constraints. These observations never reach production.
                movement = use(answer["model"])
                answer["movement"] = movement
                answer["fits_brief"] = (movement["in_range"] and movement["end"]==[0,0]
                                        and 14<=movement["width"]<=21 and 12<=movement["height"]<=17)
    return result


def compare(wheel):
    require(wheel.name==WHEEL and wheel.stat().st_size==40323314, "expected pinned Z3 wheel")
    raw = wheel.read_bytes()
    require(sha256(raw).hexdigest()==ARCHIVE, "changed Z3 wheel")
    with ZipFile(BytesIO(raw)) as z:
        library = z.read("z3/lib/libz3.so")
    require(sha256(library).hexdigest()==BINARY, "changed Z3 library")
    with TemporaryDirectory() as tmp:
        # The worker requests libz3.so.4 by name. Load only this verified binary.
        (Path(tmp)/"libz3.so.4").write_bytes(library)
        return dict(wheel=WHEEL, sha256=ARCHIVE, binary=BINARY, cases=study({"LD_LIBRARY_PATH":tmp}))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path)
    path = parser.parse_args().wheel
    report = compare(path) if path else dict(cases=study({}))
    sys.stdout.buffer.write(encode(report))
