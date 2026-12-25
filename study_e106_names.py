"""After grading only. Rename two conflicting locals in one rejected branch, on public data."""
import ast
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.instruments import incident


def compare():
    root = Path("records/e106")
    archive = root / "parallelview.zip"
    expected = decode(read(root / "results.json"))["archives"]["parallelview"]
    require(digest(read(archive)) == expected, "wrong version")
    with ZipFile(archive) as z:
        order = decode(z.read("l2/input.json"))
        data = decode(z.read("l2/runs/job/g3.json"))["material"]
    alt = data["attempts"][-1]
    require(alt["number"] == 4 and alt["selected"] == 3, "not the rejected revision")
    source = alt["text"]
    tree = ast.parse(source)
    fn = tree.body[-1]
    require(isinstance(fn, ast.FunctionDef) and fn.name == "hosts", "scope")
    rename = {"roster": "local_roster", "circles": "local_circles"}
    nodes = [node for node in ast.walk(fn) if isinstance(node, ast.Name)]
    require(set(rename) <= {n.id for n in nodes if isinstance(n.ctx, ast.Store)}
            and not set(rename.values()) & {n.id for n in nodes}, "local binding")
    lines = source.splitlines(keepends=True)
    refs = [n for n in nodes if n.id in rename]
    for n in sorted(refs, key=lambda r: (r.lineno, r.col_offset), reverse=True):
        line = lines[n.lineno - 1]
        require(line[n.col_offset:n.end_col_offset] == n.id, "unexpected span")
        lines[n.lineno - 1] = line[:n.col_offset] + rename[n.id] + line[n.end_col_offset:]
    modified = "".join(lines)
    for n in refs:
        n.id = rename[n.id]
    require(ast.dump(tree) == ast.dump(ast.parse(modified)), "logic changed")
    results = {}
    for label, code in (("rejected", source), ("renamed_only", modified)):
        result = incident(order, code)
        results[label] = dict(version=version(code), checked=result["checked"],
                              verdict=result["verdict"], errors=result["errors"])
    return results


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(compare()))
