"""Supported timing and capacity interventions on two *known* E200 drafts only."""
import ast
from itertools import product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import bindings, branching, emission, instruments
from studio_evidence import snapshot
from study_movement153 import outcomes
from study_outcome import receipts


def projection(model):
    # Parse only the known, already accepted syntax of the two short finalizers.
    source = model["finish"]
    require(len(source)<150 and source.endswith(" for _ in range(len(xs))]\nresult_2 = refused"),
            "unexpected finalizer")
    first,last = ast.parse(source).body
    require(isinstance(first,ast.Assign) and first.targets[0].id=="result_1"
            and isinstance(first.value,ast.ListComp) and len(first.value.generators)==1
            and ast.unparse(last)=="result_2 = refused","unexpected aggregation")
    term = first.value.elt
    require(all(n.id not in ("_","i","x","xs") for n in ast.walk(term) if isinstance(n,ast.Name)),
            "index-dependent term")
    return ast.get_source_segment(source,term)


def replace(text,before,after):
    require(text.count(before)==1,"unexpected slot")
    return text.replace(before,after)


def study(exam):
    root = Path("records/e200")
    pins = decode(read(root/"results.json"))["criteria"]
    tests = decode(snapshot(exam,pins)["q2.exam.json"])
    result = {}
    for key in ("basefolda","basefoldb"):
        order,book,calls = receipts(root,key,"q2")
        model = bindings.parse(order,calls[1]["response"]["text"])
        original = bindings.render(order,model)
        require(calls[1]["node"]=="scan" and original==book["attempts"][1]["text"],"changed draft")
        term = projection(model)
        def test(text):
            screen = instruments.incident(order,text)
            observed = branching.trace(order,screen)
            passed = outcomes(order,text,tests)
            require(observed["calls"] and passed is not None,"unobserved")
            return (dict(product=version(text),public=len(observed["passed"]),passed=len(passed)),
                    (observed["conditions"],passed))
        rows = []
        for limit,each in product((False,True),repeat=2):
            event = model["event"]
            if limit:
                event = replace(event,"if available[person - 1]:",
                                "if available[person - 1] and sum(loaned) < 3:")
            adjusted = dict(model,event=event)
            if each:
                adjusted.update(init=model["init"]+"\nresult_1 = []",
                                event=event+"\nresult_1.append("+term+")",finish="result_2 = refused")
            report,evidence = test(bindings.render(order,adjusted))
            if each:
                init = replace(model["init"],"\nrefused = []","")
                once = replace(event,"refused.append(event_num)","send_2 = event_num")
                emitted = emission.render(order,dict(init=init,event=once+"\nsend_1 = "+term))
                reuse,actual = test(emitted)
                require(actual==evidence,"different observed results")
                report["emit"] = reuse
            rows.append(dict(capacity=limit,each=each,**report))
        result[key] = dict(expression=term,model=version(model),trials=rows)
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]))))
