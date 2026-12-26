"""Post-production replay of public tests, tracing nested module calls only.

Report observed edges separately from the conservative static graph. Never
profile the confidential acceptance set or feed results into production.
"""
import json
import os
from pathlib import Path
import subprocess
import sys


def child():
    import runpy

    if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise SystemExit(1)
    seen = set()

    def observe(frame, event, arg):
        if event != "call" or frame.f_code.co_filename != "<candidate>":
            return
        name = frame.f_code.co_name
        if not name.isidentifier():
            return
        caller = frame.f_back
        while caller and caller.f_code.co_filename == "<candidate>":
            source = caller.f_code.co_name
            if source.isidentifier():
                edge = source, name
                if edge not in seen:
                    seen.add(edge)
                    os.write(1, json.dumps(edge).encode() + b"\n")
                break
            caller = caller.f_back

    script = Path(__file__).resolve().parent/"cpe/studio/linked_worker.py"
    sys.setprofile(observe)
    # Only the unchanged isolated child reads the payload and runs the candidate.
    runpy.run_path(str(script), run_name="__main__")


def replay(entries, source, expected):
    # A terminated or unavailable worker supplied no validated call graph.
    # The full production and acceptance replays still run independently.
    if expected == dict(verdict="Inconclusive", checked=0, errors=["worker unavailable"]):
        return dict(possible=None, exercised=None, reason="public execution inconclusive")
    specs = [dict(name=e["name"], args=["xs"], uses=[], tests=e["tests"]) for e in entries]
    raw = json.dumps(dict(source=source, functions=specs, observe=True)).encode()
    p = subprocess.run([sys.executable, "-I", "-S", "-B", Path(__file__).resolve(), "--child"],
                       cwd="/", env={}, close_fds=True, timeout=3, check=True,
                       input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    *calls, report = map(json.loads, p.stdout.splitlines())
    if report != expected:
        raise ValueError("profiling changed the public result")
    layout = report.get("layout", {})
    possible = sorted([name, sub] for name, fn in layout.items() for sub in fn["uses"])
    if any(edge not in possible for edge in calls):
        raise ValueError("unlisted dependency")
    return dict(possible=possible, exercised=sorted(calls))


def study(root):
    from zipfile import ZipFile
    from cpe.plant import decode, digest, read, require

    result = decode(read(root/"results.json"))
    rows = {}
    for mode, orders in result["arms"].items():
        path = root/(mode+".zip")
        require(digest(read(path)) == result["archives"][mode], "wrong archive")
        with ZipFile(path) as z:
            rows[mode] = {}
            for key in orders:
                order = decode(z.read(key+"/input.json"))
                require(order["linkage"] == "dag/1", "unexpected contract")
                material = decode(z.read(key+"/runs/job/g3.json"))["material"] or {}
                rows[mode][key] = [replay(order["api"], a["text"], a["screen"])
                                   for a in material.get("attempts", [])]
    return rows


if __name__ == "__main__":
    if sys.argv[1:] == ["--child"]:
        child()
    else:
        from cpe.plant import encode
        sys.stdout.buffer.write(encode(study(Path(sys.argv[1]))))
