"""Post hoc, public examples only. Separate adapter naming collisions from wrong behavior."""
import ast
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import library, redesign


def rename_locals(program,names):
    # Limit the contrast to flat local bindings in a single function.
    tree = ast.parse(program)
    fn, = tree.body
    require(fn.name=="develop","not a proposed group")
    used = {v.id for v in ast.walk(fn) if isinstance(v,ast.Name)}
    local = {v.id for v in ast.walk(fn) if isinstance(v,ast.Name) and isinstance(v.ctx,ast.Store)}
    mapping = {}
    for name in sorted(local.intersection(names)):
        new = "local_"+name
        while new in used:
            new = "local_"+new
        mapping[name] = new
        used.add(new)
    for node in ast.walk(fn):
        if isinstance(node,ast.Name) and node.id in mapping:
            node.id = mapping[node.id]
    return ast.unparse(tree), sorted(mapping), type(fn.body[-1]).__name__


def analyze(path):
    archive = path/"reframe.zip"
    report = decode(read(path/"results.json"))
    require(digest(read(archive))==report["archives"]["reframe"],"changed ledger")
    rows = {}
    with ZipFile(archive) as z:
        for key in report["arms"]["reframe"]:
            order = decode(z.read(key+"/input.json"))
            data = decode(z.read(key+"/runs/job/g3.json"))["material"] or {}
            for step in data.get("attempts",[]):
                r = step.get("revision")
                if not r or not r["compiled"] or len(step["made"])<2:
                    continue
                program = data["trial_graph"]["nodes"][r["prototype"]]["value"]["program"]
                names = step["made"]
                after,clashes,last = rename_locals(program,[a["name"] for a in order["api"]])
                entries = [a for a in order["api"] if a["name"] in names]
                def check(source):
                    code = redesign.project(source,names)
                    verdict = library.diagnose(entries,"\n".join(code[n] for n in names))
                    return dict(verdict=verdict["verdict"],checked=verdict["checked"],errors=verdict["errors"])
                rows[key] = dict(bindings=clashes,last_statement=last,original=check(program),renamed=check(after))
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(analyze(Path(sys.argv[1]))))
