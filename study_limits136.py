"""Remeasure undecided inputs on private copies. Quota and backend interventions are separate."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from shutil import copytree
import sys
from tempfile import TemporaryDirectory

from cpe.plant import decode, encode, read, require, version
from cpe.studio import smt
from cpe.studio.lineage import Lineage
from exam_studio import evaluate
from studio_evidence import snapshot
from study_outcome import receipts
from study_workshop import ordered


def probe(change_solver,exam=None,expected=None):
    base = Path("records/e136")
    records = decode(read(base/"results.json"))
    tests = snapshot(exam,records["criteria"]) if exam else None
    outcomes = {}
    with TemporaryDirectory() as tmp:
        clone = copytree(Path("cpe"),Path(tmp)/"cpe")/"studio"
        worker = clone/"smt_worker.py"
        line = 'b"rlimit", b"250000"'
        text = worker.read_text()
        require(text.count(line)==1,"unknown configuration")
        # Query only after Z3 returns unknown. Never relax process isolation.
        text = text.replace('    bind("mk_solver", ptr, ptr)',
            '    bind("solver_get_reason_unknown", text, ptr, ptr)\n    bind("mk_solver", ptr, ptr)')
        text = text.replace('reason="solver did not decide within budget"',
            'reason=z.Z3_solver_get_reason_unknown(ctx, solver).decode("ascii","replace")[:160]')
        text = text.replace('    if status == 0:',
            '    if status == 0:\n        err = z.Z3_get_error_code(ctx)\n'
            '        trace["error"] = err\n'
            '        if err:\n            trace["detail"] = z.Z3_get_error_msg(ctx,err).decode("ascii","replace")[:120]')
        worker.write_text(text.replace("mk_solver","mk_simple_solver") if change_solver else
                          text.replace(line,'b"rlimit", b"2000000"'))
        spec = spec_from_file_location("cpe.studio.remeasure",clone/"smt.py")
        larger = module_from_spec(spec)
        spec.loader.exec_module(larger)
        for mode,tasks in records["arms"].items():
            for key in tasks:
                order,data,_ = receipts(base,mode,key)
                for node in ordered(Lineage(**data["trial_graph"])):
                    if node["kind"]!="formulation":
                        continue
                    item = node["value"]
                    if item["result"]["status"]!="unknown":
                        continue
                    source = item["source"]
                    require(smt.run(source)==item["result"],"baseline drift")
                    change = larger.run(source)
                    code = version(node)
                    passed = None
                    if change["status"]=="sat":
                        candidate = {k:change["model"][k] for k in order["fields"]}
                        if tests:
                            passed = evaluate(order,encode(candidate).decode(),
                                              decode(tests[key+".exam.json"]))["verdict"]=="Pass"
                        else:
                            passed = expected[code]["passed"]
                    outcomes[code] = dict(mode=mode,key=key,source=version(source),
                                           observed=change,passed=passed)
    return outcomes


if __name__=="__main__":
    outputs = {}
    for method in ("budget","simple_solver"):
        use_simple = method=="simple_solver"
        outputs[method] = (probe(use_simple,Path(sys.argv[1])) if len(sys.argv)>1 else
                           probe(use_simple,expected=decode(read(Path("records/e136/limits.json")))[method]))
    sys.stdout.buffer.write(encode(outputs))
