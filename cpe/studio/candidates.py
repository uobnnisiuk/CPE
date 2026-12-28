"""Order-local use tests for concrete assignments. Never a release decision."""
from ..plant import encode, version
from . import design, ground, instruments as io, operating


def request(order, prompt, trait=False):
    """Derive the experiment without exposing solver notes, witnesses or history."""
    task = ("Implement probe(xs) for ANY proposed design, not a search. Input xs contains "
            "the proposed integers for "+io.compact(order["fields"])+" in that exact order. "
            "From the original sources, replay using the proposal. Compute actual consequences "
            "in order, including any applicable exceptions at their stated scope. Compare "
            "them with the proposed fields and requirements. Return a nonempty flat dict "
            "of short condition names to Python booleans (True if met). Check all bounds "
            "and relationships. Keep the same keys for every proposal. Only write the "
            "indented body.")
    text = prompt(order,"probe",[],{},task).replace("with xs=[]","with xs in field order",1)
    return dict(format="python",start=ground.HEADER,
                text=((operating.EXECUTION+"\n" if trait else "")+text).replace("<|","< |"))


def choices(order, text, result):
    """Canonicalize by name, rejecting partial or out-of-contract offers."""
    options = {"current":design.read_design(order,text)}
    if result.get("status")=="sat":
        for name in ("model","alternative"):
            options[name] = design.projection(order,result.get(name))
    return {k:v for k,v in options.items() if v}


def decide(checks):
    """Keep a supported current product. Do not count missing evidence as a rejection."""
    if not checks:
        return None
    if checks.get("current") and all(checks["current"].values()):
        return "current"
    first = next(iter(checks.values()))
    if not first or any(not row or row.keys()!=first.keys() for row in checks.values()):
        return None
    return next((k for k,row in checks.items() if all(row.values())), "none")


def joint_choice(checks, within):
    """Break a tie only when the current design contradicts the formulation."""
    choice = decide(checks)
    if choice=="current" and within=="unsat":
        for label in ("model","alternative"):
            if checks.get(label)=={"feasible":True}:
                return label
    return choice


def compact(order, prompt, trait=False):
    from .finite import unpack
    # Keep the existing name binding but collect the trace inside the entry point.
    head = ground.HEADER + unpack(order["fields"])
    task = ("Complete only the indented body of probe(xs). xs is one proposed list of "
            "integers for "+io.compact(order["fields"])+" in that order. Return a single "
            "Python bool: True exactly if the original requirements are satisfied, else "
            "False. Reproduce actual outcomes step by step. Apply exceptions at the stated "
            "time and scope. Compare calculated results against the proposal. Check every "
            "bound and relation. No search, comments or reports.")
    text = prompt(order,"probe",[],{},task).replace("with xs=[]","with xs in field order",1)
    return dict(format="python",start=head,
                text=((operating.EXECUTION+"\n" if trait else "")+text).replace("<|","< |"))


def boolean(result):
    value = result.get("value")
    return {"feasible":value} if result["ok"] and type(value) is bool else None


def reuse(cell,order,rows,files,origin,current,integrate,put,infer,dispatch,observe,prompt):
    """Keep a negative witness as evidence about a point, not the whole domain."""
    from . import finite, forward, lab_worker, reinvest

    fields = order["fields"]
    source = files["probe.py"]
    head = ground.HEADER+finite.unpack(fields)
    if not source.startswith(head):
        return None
    wrapper = finite.adapter(fields)+source.removeprefix(head)
    if not lab_worker.valid({"probe.py":wrapper},"probe",[]):
        return None
    for method in ("offers","forward" if cell.style=="forward" else "domains"):
        if not reinvest.fits(cell,[],3):
            break
        if method=="forward":
            xs,ref = forward.explore(cell,order,files,origin,None,None,put,infer,observe,prompt)
        else:
            if method=="offers":
                grid = [sorted({row[k] for row in rows.values()}) for k in fields]
                if sum(len(axis)>1 for axis in grid)<2:
                    continue
            else:
                if not reinvest.fits(cell,[520],3):
                    break
                domains = finite.domains_for(order,infer)
                grid = [domains[k] for k in fields] if domains else []
            usable = lab_worker.bounded(grid)
            anchor = put("search-input",dict(method=method,grid=grid,usable=usable,
                        source=version(source),wrapper=version(wrapper)),origin)
            xs,ref,matched = None,anchor,0
            if usable and reinvest.fits(cell,[],3):
                result = dispatch("enumerate","L1",lambda:cell.tool("L1",finite.DEVICE.spec,wrapper,grid),
                                  [version(wrapper),version(grid)])
                ref = put("reuse-result",dict(domain=anchor,result=result),anchor)
                if not result["ok"]:
                    return "search unavailable"
                xs = result["value"]["first"]
                matched = result["value"]["matched"]
            if cell.style=="contrast" and method=="domains" and matched>1:
                from . import counterexample
                xs,ref = counterexample.narrow(cell,order,files,ref,grid,xs,put,infer,dispatch,observe,prompt)
            elif cell.style=="clauses" and method=="domains" and matched>1:
                from . import clauses
                xs,ref = clauses.narrow(cell,order,files,ref,grid,xs,put,infer,dispatch,prompt)
            elif cell.style in ("fresh","clauses","contrast","predict") and method=="domains" and matched!=1:
                xs,ref = forward.explore(cell,order,files,ref,grid if usable else None,
                                         xs,put,infer,observe,prompt)
        if xs is None or not reinvest.fits(cell,[],2):
            continue
        repeat,obs = observe(files,"probe",xs,private=True)
        row = dict(zip(fields,xs,strict=True))
        if boolean(repeat)!={"feasible":True} or row in rows.values():
            return "inconsistent measurement"
        link = put("rechecked",dict(origin=origin,row=row,measurement=obs),ref,obs)
        design.adopt((encode(row).decode(),link),current,integrate,put,"enumerated")
        return "constructed from "+method
    return None


def compare(cell, order, current, integrate, put, infer, dispatch, observe, prompt, evidence, offer):
    """Check distinct proposals, or the draft alone when starting a finite search.

    None delegates to the unmodified translation path. A completed negative test
    is different from a failed instrument. Only the workshop can install a draft.
    """
    from . import derive, lab_worker, reinvest

    base = current()
    rows = choices(order,base["text"],evidence["result"] if evidence else {})
    if offer and ("alternative" not in rows or rows.get("model")==rows["alternative"]):
        return None
    if not reinvest.fits(cell,[reinvest.EXPERIMENT],len(rows)+1):
        put("comparison-skipped",dict(reason="reserve"),offer[1] if offer else base["candidate"])
        return None

    msg = compact(order,prompt)
    response = infer("use-test","L1",msg,reinvest.EXPERIMENT)
    files = {"probe.py":msg["start"]+response}
    program = put("use-test",dict(order=version(order),message=version(msg),
                  response=version(response),files=files),base["candidate"])
    observations = {}

    def resolve(options, origin, retry, within):
        checks, refs = {}, {}
        for label,row in options.items():
            xs = [row[k] for k in order["fields"]]
            key = tuple(xs)
            if key not in observations:
                if lab_worker.valid(files,"probe",xs) and reinvest.fits(cell,[],2):
                    result, ref = observe(files,"probe",xs,private=True)
                    observations[key] = boolean(result),ref
                else:
                    checks[label] = None
                    continue
            checks[label],refs[label] = observations[key]
        choice = joint_choice(checks,within) if cell.style=="joint" else decide(checks)
        ref = put("comparison" if offer else "draft-check",dict(program=program,base=base["candidate"],rows=options,
                  samples=refs,checks=checks,choice=choice,retry=retry),
                  origin,program,base["candidate"],*refs.values())
        if choice in ("model","alternative"):
            design.adopt((encode(options[choice]).decode(),ref),current,integrate,put)
        return choice, checks, ref

    choice, checks, ref = resolve(rows,offer[1] if offer else base["candidate"],False,
                          evidence.get("current_within_model") if evidence else None)
    if cell.style=="predict" and not offer and choice=="current":
        from . import predict
        first = [rows["current"][k] for k in order["fields"]]
        changed = predict.review(cell,order,files,ref,first,integrate,current,put,infer,observe,prompt)
        if changed:
            return changed
    if cell.style in ("reuse","forward","fresh","clauses","contrast","predict") and choice=="none":
        return reuse(cell,order,rows,files,ref,current,integrate,put,infer,dispatch,observe,prompt) or "no supported proposal"
    if not offer:
        return "source test: "+(choice or "unconfirmed")
    if choice is None:
        # No affirmative measurement. Avoid overriding a measured contradiction.
        if not checks.get("model") or checks["model"]["feasible"]:
            return None
        return "unconfirmed comparison"
    if choice=="none" and reinvest.fits(cell,[derive.PROGRAM],6):
        # One new derivation, no rejected formula, inferred cause or old design notes.
        task = ("Derive a fresh formulation from the sources. A fallible independent test "
                "did not support the following proposals. Recheck the actual conditions. "
                "Do not add constraints excluding examples.")
        fresh,new = design.experiment(cell,order,current,task,io.compact(list(rows.values())),
                                      infer,dispatch,put)
        if new:
            choice,_,_ = resolve(choices(order,base["text"],fresh["result"]),new[1],True,
                               fresh.get("current_within_model"))
    return "source test: "+(choice or "unconfirmed")
