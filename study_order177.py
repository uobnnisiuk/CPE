"""Offline E177 sensitivity to assertion order under the unchanged Z3 contract."""
from itertools import permutations
import subprocess
import sys
from cpe.studio import smt_worker
from cpe.studio import smt
from cpe.studio.lineage import Lineage
from cpe.plant import encode, require, version
from cross_plot177 import MODES, ROOT, checked
from study_outcome import receipts
from study_workshop import ordered
from study_translation177 import use


def exit_status(source):
    # The exact same worker, isolation, limits and inputs as the simple call.
    return subprocess.run([sys.executable, "-I", "-S", "-B", smt_worker.__file__, "simple"],
                          cwd="/", env={}, input=source.encode(), close_fds=True,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3).returncode


def study():
    rows = checked(ROOT/"plot.json")
    _, data, _ = receipts(ROOT, "midtrans", "f2")
    result = {"original_midtrans": []}
    for node in ordered(Lineage(**data["trial_graph"])):
        if node["kind"] == "formulation":
            original = node["value"]["source"]
            result["original_midtrans"].append(dict(
                formula=version(original), default=smt.run(original)["status"],
                simple_exit=exit_status(original)))
    # Public brief only. The reduction to these relations is independently
    # checked against every path by study_translation177.mapping_matches.
    fields = ("ne","se","sw","nw")
    reference = "(and " + " ".join(f"(>= {k} 1) (<= {k} 9)" for k in fields) + """
        (= (+ (* 2 ne) se) (+ (* 3 sw) nw)) (= (+ ne (* 3 nw)) (+ (* 2 se) sw))
        (>= (+ (* 2 ne) se) 14) (<= (+ (* 2 ne) se) 21)
        (>= (+ (* 2 se) sw) 12) (<= (+ (* 2 se) sw) 17))"""
    decl = "".join(f"(declare-const {k} Int)\n" for k in fields)
    for mode in MODES:
        t = rows[mode]["math"]
        call, = [e["details"] for e in t["events"] if e["event"]=="Inference"]
        assertions = call["message"]["start"] + call["response"]["text"]
        source = decl + assertions
        names, script = smt_worker.constraints(source)
        require(names==dict.fromkeys(fields, "Int"), "unexpected variables")
        terms = [" ".join(w[1:]) for w in smt_worker.forms(script.decode()) if w[0]=="assert"]
        test = decl + "(assert (xor " + reference + " (and " + " ".join(terms) + ")))"
        result[mode] = dict(formula=version(source), disagreement=smt.run(test)["status"])
        if mode!="basetrans":
            continue
        lines = assertions.splitlines()
        require(len(lines)==len(terms)==7, "expected seven single-line assertions")
        groups = dict(bounds=lines[:1], size=lines[1:5], closure=lines[5:])
        runs = result[mode]["permutations"] = []
        for order in permutations(groups):
            text = decl + "\n".join(line for name in order for line in groups[name])
            require(runs or source.rstrip()==text, "original order")
            std, other = (smt.run(text,engine) for engine in ("default","simple"))
            runs.append(dict(order=order, default=std["status"], simple=other["status"],
                             repeat_exit=exit_status(text) if other["status"]=="unavailable" else None,
                             actual=use(other.get("model"))))
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
