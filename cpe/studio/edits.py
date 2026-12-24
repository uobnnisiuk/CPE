"""Bounded tests of executable changes. Only the existing isolated judge runs code."""
import ast

from ..generative import equipment
from ..plant import require, version
from ..resources import Device, Need
from ..generative.worker import exact
from . import bench, differential, instruments as io, links, preserve


def moves(draft):
    """Narrow an update into one of the immediately preceding conditional's arms."""
    candidates = {}
    if not 0 < len(draft.encode()) <= 8192:
        return candidates
    try:
        tree = ast.parse(draft)
        for node in ast.walk(tree):
            for field in ("body", "orelse"):
                body = getattr(node, field, None)
                if type(body) is not list:
                    continue
                for pos, branch in enumerate(body[:-1]):
                    stmt = body[pos+1]
                    if not isinstance(branch, ast.If) or not isinstance(stmt,(ast.Assign, ast.AugAssign)):
                        continue
                    for arm in ("body", "orelse"):
                        dest = getattr(branch, arm)
                        del body[pos+1]
                        dest.append(stmt)
                        try:
                            source = ast.unparse(tree)+"\n"
                        finally:
                            dest.pop()
                            body.insert(pos+1,stmt)
                        if len(source.encode())<=8192 and "<|" not in source:
                            candidates["m"+str(len(candidates)+1)] = dict(
                                change=ast.unparse(stmt), branch=ast.unparse(branch.test),
                                when=arm=="body", line=stmt.lineno, source=source)
                        if len(candidates)==6:
                            return candidates
        return candidates
    except (ValueError, SyntaxError, RecursionError, OverflowError):
        return {}


def trial(order, body, contrast):
    """One logged batch of at most six fixed experiments. No LLM calls in the batch."""
    require(order["kind"]==io.CODE, "maintenance only")
    rows, executions = {}, 0
    if contrast is None:
        options = moves(body)
    else:
        require(contrast["original"]==version(body), "unrelated trial")
        options = bench.options(order["files"]["module.py"], body)
        witnesses = [r for r in preserve.witnesses(contrast)
                     if "value" in r["installed"] and "value" in r["candidate"]]
        require(witnesses,"no usable comparison")
    for key,item in options.items():
        code = item["source"]
        if contrast is None:
            spec = dict(io.signature(order),tests=order["examples"])
            executions += 1
            report = equipment.inspect(code,[spec],observe=True)
            passed = equipment.passes(report,[spec])
        else:
            spec = dict(io.signature(order),probes=[w["input"] for w in witnesses])
            seen,error = differential._observe(code,spec)
            executions += 1
            repaired = [] if error else [w for w,v in zip(witnesses,seen,strict=True)
                                          if exact(w["installed"],v)]
            report, passed = dict(verdict="unconfirmed", observation=seen, error=error), False
            if repaired:
                # Observe, then independently re-exercise the same candidate and input.
                report = bench.retry(order,code,contrast,repaired[0])
                executions += 1
                passed = report["verdict"]=="Pass"
                report.update(observation=seen, restored_count=len(repaired))
        rows[key] = dict(candidate=version(code),passed=passed,check=report)
    return dict(input=version(body),executions=executions,trials=rows)


DEVICE = Device("edit-experiments/1", Need("vary","sandbox","draft+contrast/1",
                "local-tests/1","production"),frozenset({"L1"}),trial)


def winners(options, results):
    require(results["trials"].keys()==options.keys(), "missing trial")
    passed = {}
    for key,row in results["trials"].items():
        require(row["candidate"]==version(options[key]["source"]), "wrong variant")
        if row["passed"] is True:
            passed[key] = {k:v for k,v in options[key].items() if k!="source"}
    return passed


def narrow(cell, order, ws, dispatch):
    """Only promote an unambiguous repair of a known public failure to a new draft."""
    require(ws.current["check"]["verdict"]=="Fail", "no public failure")
    draft = ws.shelf[ws.current["name"]]
    require(version(draft)==ws.current["digest"],"stale draft")
    options = moves(draft)
    if not options:
        return False
    args = (order,draft,None)
    result = dispatch("vary","L1",lambda:cell.tool("L1",DEVICE.spec,*args),args)
    candidates = winners(options,result)
    key = next(iter(candidates)) if len(candidates)==1 else None
    ws.record("narrow",version(draft),dict(choices=candidates,selection=key,receipt=version(result)))
    if not key:
        return False
    cell.totals["repairs"] += 1
    ws.save(options[key]["source"],result["trials"][key]["check"])
    return True


def decide(brief, draft, options, result, infer):
    """Nominate the edit and its actual measurement together, or keep the original."""
    passed = winners(options,result)
    if not passed:
        return None
    views = {key:dict(edit=patch, witness=result["trials"][key]["check"]["witness"])
             for key,patch in passed.items()}
    info = ("Proposed minimal edits. Each passed every public example, preserved the previous "
            "agreements and restored the installed behavior for its witness:\n"+io.compact(views))
    prompt = (brief+"\nCurrent implementation:\n"+draft+"\n"+info+
              "\nUse the requirements to decide if restoring this output is desirable. "
              "The installed module has a defect. Restore only behavior outside the requested change. "
              "Compare the exact formulas, especially boundary cases. Choose one tested edit or keep. "
              "Justify in at most 45 words.")
    if len(prompt)>8200 or "<|" in prompt:
        return None
    fields = dict(edit=dict(type="string",enum=[*passed,"keep"]), reason=dict(type="string"))
    reply = infer("choose-tested","L3",dict(format="json",text=prompt,schema=links.format_object(fields)),230)
    row = links.read_reply(reply,fields)
    if not row or not all(type(x) is str and x.strip() and len(x)<=950 and "<|" not in x for x in row.values()):
        return None
    key = row["edit"]
    if key=="keep":
        return dict(action="keep",reason=row["reason"])
    if key in passed:
        return dict(action="revise",patch=key,reason=row["reason"],operation=passed[key],
                    difference=views[key]["witness"])
    return None
