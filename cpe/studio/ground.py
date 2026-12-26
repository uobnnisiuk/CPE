"""E141. Acquire an order-local executable observation before resolving a dispute."""
from ..plant import encode, version
from . import design, derive, instruments as io, lab_worker, reinvest, relay

HEADER = "def probe(xs):\n"


def checks(result):
    data = result.get("value")
    if (result["ok"] and type(data) is dict and data
            and all(k.strip() and type(v) is bool for k,v in data.items())):
        return data
    return None


def develop(cell,order,current,integrate,put,infer,dispatch,observe,prompt):
    notes = design.interpret(order,infer,put)
    if not notes:
        return None,""
    initial = current()
    fields = order["fields"]
    read = lambda text: design.read_design(order,text)
    draft = read(initial["text"])
    if notes["route"]=="given" and draft:
        return "direct assignment proposed",""
    first,offer,_ = design.formulate(cell,order,current,put,infer,dispatch,mapping=notes)
    if offer and first.get("current_within_model")=="sat":
        return "consistent within model",""
    alternative = read(offer[0]) if offer else None
    rows = {k:v for k,v in [("current",draft),("witness",alternative)] if v}
    samples = []
    errors = []
    apparatus = None

    def finish(choice,reason,projection=None,route="project"):
        put("resolution",dict(choice=choice,reason=reason,base=initial["candidate"],
                              samples=samples),initial["candidate"])
        if projection and reinvest.fits(cell,[],1):
            design.adopt(projection,current,integrate,put,route)
            return "applied "+choice,""
        return reason,""

    def generate(name,task,testing):
        text = prompt(order,"probe",[],{},task)
        if testing:
            text = text.replace("with xs=[]","with xs=an integer list in field order",1)
        msg = dict(format="python",start=HEADER,text=text.replace("<|","< |"))
        source = HEADER+infer(name,"L1",msg,reinvest.EXPERIMENT)
        sources = {"probe.py":source}
        ref = put(name,dict(request=version(order),task=task,source=source),initial["candidate"])
        return (sources,ref) if lab_worker.valid(sources,"probe",[]) else None

    def measure(device,label,row):
        xs = [row[k] for k in fields] if row else []
        if not device or not reinvest.fits(cell,[],2) or not lab_worker.valid(device[0],"probe",xs):
            return None
        raw,ref = observe(device[0],"probe",xs,private=True)
        result = checks(raw) if row else read(encode(raw.get("value")).decode())
        if not raw["ok"]:
            errors.append(str(raw.get("error","unusable result"))[:200])
            result = None
        samples.append(put("source-case",dict(apparatus=device[1],observation=ref,
                           label=label,row=row,result=result),device[1],ref))
        return result

    # Bind by name, independent of canonical JSON key ordering. No candidate,
    # notes, past code or execution history in this context.
    question = ("What must hold for an arbitrary proposed assignment? Derive your own "
                "tests directly from the source files. Reproduce their operations or "
                "relationships. Respect scope, identity and revisions. xs contains values "
                "for "+io.compact(fields)+" in that order. Return a nonempty flat dictionary "
                "of short condition names to computed booleans, True if satisfied. "
                "Test all requirements separately. Do not solve for particular values.")
    observed = {}
    for attempt in range(2):
        if not rows or not reinvest.fits(cell,[reinvest.EXPERIMENT],len(rows)+1):
            break
        apparatus = generate("source-test",question,True)
        observed = {k:measure(apparatus,k,row) for k,row in rows.items()}
        if all(observed.values()) or not apparatus:
            break
        # Give a failed instrument only its own code and the operation error.
        problem = errors[-1] if errors else "incomplete boolean map"
        question += ("\nReplace the unusable function. "+problem+"\n"+
                     relay.clip(apparatus[0]["probe.py"],2200))
    def supports(name):
        return bool(observed.get(name)) and all(observed[name].values())

    if offer:
        if (not observed.get("current") or not observed.get("witness")
                or set(observed["current"])!=set(observed["witness"])):
            if observed.get("witness") and not supports("witness"):
                return finish("current","projection contradicted, baseline unconfirmed")
            return finish("witness","no comparable evidence",offer)
        if supports("witness"):
            return finish("witness","no counterexample to the projection",offer)
        if supports("current"):
            return finish("current","projection contradicted")
    elif supports("current"):
        return finish("current","no contrary model and no observed violation")

    # Neither route has produced a supported design. Rebuild the relations,
    # then switch representation if necessary. Keep a screen in reserve.
    facts = relay.clip(io.compact(dict(inputs=rows,tests=observed)),1300)
    history = facts+"\nLast model: "+relay.clip(io.compact(first),1450)
    if offer and reinvest.fits(cell,[derive.PROGRAM],6):
        task = ("Rebuild the model from the source. Both proposals failed independent "
                "Python checks. Identify the unsupported assumptions, retain correct "
                "relationships and repair the disputed ones. Checks are fallible.")
        model,new = design.experiment(cell,order,current,task,history,infer,dispatch,put,
                                     mapping=notes)
        if new:
            row = read(new[0])
            observed["revised"] = measure(apparatus,"revised",row)
            if supports("revised") and set(observed["revised"])==set(observed["current"]):
                return finish("revised","retested revised model",new)
        history = facts+"\nRevision: "+relay.clip(io.compact(model),1450)
    if apparatus and any(observed.values()) and reinvest.fits(cell,[reinvest.EXPERIMENT],3):
        task = ("Use a different representation to compute a solution from the original "
                "data. Derive the rules yourself. Return exactly one dictionary with integer "
                "values for all output fields. No test labels or explanation. Fallible "
                "previous attempts and observations:\n"+history)
        device = generate("compute-design",task,False)
        computed = measure(device,"computed",None)
        if computed:
            observed["replay"] = measure(apparatus,"replay",computed)
            if supports("replay") and all(not v or set(v)==set(observed["replay"])
                                          for v in observed.values()):
                return finish("computed","retested calculation",
                              (encode(computed).decode(),device[1]),"calculated")
    return finish("current","dispute unresolved")
