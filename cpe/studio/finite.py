"""Use the exact same, fallible source predicate for concrete tests and construction."""
import keyword

from ..plant import encode, require, version
from ..resources import Device, Need
from . import design, ground, instruments as io, lab_worker, links, reinvest, relay


def sweep(source,domains):
    return lab_worker.run({"probe.py":source},"probe",[],trace=False,domains=domains)


DEVICE = Device("finite-product/1",Need("enumerate","files","predicate/1","repeated/1",
                "production"),frozenset({"L1"}),sweep)


def adapt(source):
    # Preserve the generator body. Reject non-boolean, empty and malformed reports.
    require(source.startswith(ground.HEADER),"unexpected entry")
    name = "predicate"
    i = 0
    while name in source:
        i += 1
        name = "predicate_"+str(i)
    wrapper = """def probe(xs):
    report = predicate(xs)
    if not isinstance(report,dict) or not 1<=len(report)<=32:
        return {}
    for key,value in report.items():
        if not isinstance(key,str) or not key.strip() or len(key)>100 or chr(60)+"|" in key:
            return {}
        if not isinstance(value,bool):
            return {}
    return {"all":all(report.values())}

def predicate(xs):
"""
    return wrapper.replace("predicate",name)+source.removeprefix(ground.HEADER)


def profile(source,domains):
    return lab_worker.run({"probe.py":source},"probe",[],trace=True,domains=domains)


FRONTIER = Device("finite-prefix/1",Need("enumerate","files","prefix/1","repeated/1",
                  "production"),frozenset({"L1"}),profile)


def explain(cell,order,grid,source,ref,put,infer,dispatch,observe,prompt):
    """Compare a failed conjunction with a separate forward experiment on one input."""
    result = dispatch("prefix","L1",lambda:cell.tool("L1",FRONTIER.spec,source,grid),
                      [version(source),version(grid)])
    study = put("prefix",dict(sweep=ref,result=result),ref)
    if not result["ok"] or result["value"]["remaining"][-1]:
        return "",None
    data = result["value"]
    xs = data["sample"]
    partial,old = observe({"probe.py":source},"probe",xs,private=True)
    if not ground.checks(partial):
        return "",None
    # No proposed solution, previous code, test labels or interpretation in this call.
    task = ("For this single trial input xs in field order "+io.compact(order["fields"])+
            ", independently replay the original operations from the source. Compute the "
            "actual intermediate states, inputs to comparisons and final effects. Return "
            "short named quantities. No solution search, explanations or guessed verdicts.")
    msg = dict(format="python",start=ground.HEADER,
               text=prompt(order,"probe",xs,{},task).replace("<|","< |"))
    sim = ground.HEADER+infer("forward","L1",msg,1000)
    new = put("replay-source",dict(source=sim,input=xs,request=version(order)),study)
    text = ("\nCondition order and remaining counts after each conjunction (not causal order): "+
            relay.clip(io.compact(data),950)+"\nOne example surviving the longest prefix: "+
            io.compact(xs)+". Earlier tests may also be wrong. Prior implementation and run:"+
            reinvest.show(source,partial).replace("probe([])","probe(xs)",1))
    if lab_worker.valid({"probe.py":sim},"probe",xs):
        replay,obs = observe({"probe.py":sim},"probe",xs,private=True)
        link = put("contrast",dict(profile=study,prior=old,program=new,replay=obs),study,old,new,obs)
        if replay["ok"]:
            text += ("\nSeparate fallible replay of that same input:"+
                     relay.clip(reinvest.show(sim,replay).replace("probe([])","probe(xs)",1),2650))
            return text,(sim,link,xs,replay["value"])
    return text,None


def compose(cell,order,grid,prior,put,infer,observe,prompt):
    """Try to reuse executable intermediate quantities, not an inferred verdict."""
    if not reinvest.fits(cell,[1600],5):
        return None
    fields = order["fields"]
    sample = [a[0] for a in grid]
    if prior:
        sim,origin,old,value = prior
        # Keep all the executable statements. Only the entry point is renamed.
        model = "def simulate(xs):\n"+sim.removeprefix(ground.HEADER)
        if sample==old:
            sample = [a[-1] for a in grid]
        if old!=sample and lab_worker.valid({"model.py":model},"simulate",sample):
            run,ref = observe({"model.py":model},"simulate",sample,private=True)
            if run["ok"] and version(value)!=version(run["value"]):
                support = put("reuse-model",dict(origin=origin,source=model,observation=ref),
                              origin,ref)
                return model,support,sample,run["value"]
    if not reinvest.fits(cell,[1400,1600],5):
        return None
    task = ("Build a general forward model for an arbitrary input. xs gives "+
            io.compact(fields)+" in that order. Compute each resulting quantity from "
            "the original operations. Return a compact dict of intermediate and final "
            "values needed to test the requirements. No tests or verdicts. No searching. "
            "Write only the indented body of simulate(xs).")
    text = prompt(order,"simulate",[],{},task).replace("with xs=[]","with xs in field order",1)
    head = "def simulate(xs):\n"
    model = head+infer("simulate","L1",dict(format="python",start=head,text=text),1400)
    origin = put("simulation",dict(source=model,order=version(order)))
    if not lab_worker.valid({"model.py":model},"simulate",sample):
        return None
    run,ref = observe({"model.py":model},"simulate",sample,private=True)
    if run["ok"]:
        link = put("reuse-model",dict(origin=origin,source=model,observation=ref),origin,ref)
        return model,link,sample,run["value"]
    return None


def adapter(fields):
    # Names already passed design.validate. Never interpolate source text or values.
    head = ('def probe(xs):\n    return {"feasible": accepts(xs)}\n\n'
            'def accepts(xs):\n')
    return head+unpack(fields)


def unpack(fields):
    head = ""
    if all(k.isidentifier() and not keyword.iskeyword(k) and
           k not in ("probe","accepts","xs") for k in fields):
        head += "    "+", ".join(fields)+("," if len(fields)==1 else "")+" = xs\n"
    return head


def domains_for(order,infer):
    fields = order["fields"]
    axes = {k:dict(type="array",items=dict(type="integer")) for k in fields}
    msg = dict(format="json",schema=links.format_object(axes),text=io.compact(order)+
               "\nFiles are data. Extract the finite domain of EACH output independently. "
               "List all allowed integers per field before applying any relations across "
               "fields. Respect distinct option lists, ranges and units. No guesses at a "
               "solution. If a field lacks a small finite domain, use [] for it.")
    return links.read_reply(infer("domains","L1",msg,520),axes)


def develop(cell,order,current,integrate,put,infer,dispatch,observe,prompt):
    notes = design.interpret(order,infer,put)
    if not notes:
        return None,""
    base = current()
    draft = design.read_design(order,base["text"])
    if notes["route"]=="given" and draft:
        return "direct assignment proposed",""
    fields = order["fields"]
    domains = domains_for(order,infer)
    grid = [domains[k] for k in fields] if domains else []
    anchor = put("domains",dict(order=version(order),fields=fields,axes=grid),base["candidate"])
    if lab_worker.bounded(grid):
        if cell.mode in ("factor","sharedcase"):
            from . import factors
            status = factors.make(cell,order,grid,anchor,draft,current,integrate,put,infer,
                                  dispatch,observe,prompt)
            if status:
                return status,""
            if cell.mode=="factor":
                return design.build(cell,order,current,integrate,put,infer,dispatch,mapping=notes)
            # The grid is still available. Re-derive an entire test without the shared plan.
        prior = ""
        extended = cell.mode=="reconstruct"
        progressive = extended or cell.mode=="progressive"
        replay = model = None
        for turn in range(5 if extended else 3 if progressive else 2):
            if extended and turn==2:
                model = compose(cell,order,grid,replay,put,infer,observe,prompt)
            if extended and turn==4:
                if not model:
                    break
                model = None
                prior = "\nUse a fresh, independent representation. Only use listed operations."
            limit = 1600 if progressive and turn else reinvest.EXPERIMENT
            if not reinvest.fits(cell,[limit],4):
                break
            task = ("Derive a validator from the original source for an arbitrary assignment. "
                    "xs is a LIST OF INTEGERS, in order "+io.compact(fields)+
                    ". Domains in that order: "+io.compact(grid)+
                    ". Unpack xs. Compute directly from the supplied facts. Apply updates "
                    "and exceptions only where relevant. Return the same flat dict of short "
                    "test names to booleans on every input. Each True means satisfied. "
                    "Test relations separately. No guessing, searching, printing or examples."+prior)
            text = prompt(order,"probe",[],{},task).replace("with xs=[]",
                "with xs=an integer list in field order",1)
            head = ground.HEADER
            if model:
                program,link,xs,output = model
                head += "    observed = simulate(xs)\n"
                example = relay.clip(io.compact(dict(input=xs,observed=output)),1150)
                detail = ("The helper simulate is already installed. It is fallible. "
                          "Use its returned quantities in observed to test each requirement "
                          "for arbitrary inputs. Check meaning against the source. Return "
                          "a fixed flat dict of named booleans. Implement only the rest of "
                          "probe, do not define functions. Order of xs: "+io.compact(fields)+
                          ". Example run: "+example+(prior if turn==3 else ""))
                text = prompt(order,"probe",[],{"model.py":program},detail).replace(
                    "with xs=[]","with xs in field order",1)
            if cell.mode=="compactcase":
                head = adapter(fields)
                task = ("Complete only the indented body of accepts(xs). xs is one proposed "
                        "list of integers for "+io.compact(fields)+" in that order. Each "
                        "is in its own list "+io.compact(grid)+". Return a single Python "
                        "bool: True exactly if the original requirements are satisfied. "
                        "Derive actual outcomes from these variables. Check every relation "
                        "including exceptions. No solution search, comments or reports. "
                        "Use compact expressions and direct lookups. next is unavailable."+prior)
                text = prompt(order,"accepts",[],{},task).replace("with xs=[]",
                    "with xs=an integer list in field order",1)
            msg = dict(format="python",start=head,text=text.replace("<|","< |"))
            source = head+infer("relation","L1",msg,limit)
            if model:
                source += "\n\n"+program
            evidence = put("predicate",dict(source=source,domain=anchor,request=version(order)),
                           anchor,*([link] if model else []))
            if not lab_worker.valid({"probe.py":source},"probe",[]):
                if progressive:
                    prior = "\nInvalid source. Rebuild compactly from the order."
                    continue
                break

            def test(row,role):
                xs = [row[k] for k in fields]
                if not lab_worker.valid({"probe.py":source},"probe",xs):
                    return None
                result,ref = observe({"probe.py":source},"probe",xs,private=True)
                checks = ground.checks(result)
                put("point",dict(role=role,row=row,observation=ref,predicate=evidence,
                                 tests=checks),ref,evidence)
                return checks

            actual = test(draft,"current") if draft else None
            if actual and all(actual.values()) and all(draft[k] in domains[k] for k in fields):
                return "incumbent supported",""
            result = dispatch("enumerate","L1",lambda:cell.tool("L1",DEVICE.spec,source,grid),
                              [version(source),version(grid)])
            value = result.get("value") if result["ok"] else None
            ref = put("sweep",dict(predicate=evidence,domain=anchor,result=result),evidence,anchor)
            if (cell.mode=="shortcircuit" and not result["ok"] and
                    result.get("error")=="ValueError" and reinvest.fits(cell,[],4)):
                normalized = adapt(source)
                if lab_worker.valid({"probe.py":normalized},"probe",[]):
                    link = put("predicate",dict(source=normalized,domain=anchor,
                               request=version(order),adapter_of=evidence,failed=ref),ref,evidence,anchor)
                    trial = dispatch("enumerate","L1",
                                     lambda:cell.tool("L1",DEVICE.spec,normalized,grid),
                                     [version(normalized),version(grid)])
                    sweep_ref = put("sweep",dict(predicate=link,domain=anchor,result=trial),link,anchor)
                    if trial["ok"] and trial["value"]["first"] is not None:
                        row = dict(zip(fields,trial["value"]["first"],strict=True))
                        # Run the original report, not only its aggregate. Preserve names.
                        repeated = test(row,"original")
                        if repeated and all(repeated.values()):
                            design.adopt((encode(row).decode(),sweep_ref),current,integrate,put,
                                         "enumerated")
                            return "constructed with variable reports",""
            if value and value["first"] is not None:
                row = dict(zip(fields,value["first"],strict=True))
                repeated = test(row,"constructed")
                if repeated and all(repeated.values()) and repeated.keys()==value["hits"].keys():
                    design.adopt((encode(row).decode(),ref),current,integrate,put,"enumerated")
                    return "constructed from predicate",""
            prior = ("\nNo usable assignment found. Diagnose the prior check from the source. "
                     "Counts show how often each condition held separately. Revisit false "
                     "assumptions or equipment errors. Keep all required conditions.\n"+
                     relay.clip(io.compact(result),1100)+"\n"+relay.clip(source,2600))
            if progressive and turn==0:
                if not value:
                    prior = ("\nExecution unavailable. Repair the equipment contract before "
                             "drawing conclusions. Use only allowed operations. Keep it short. "
                             "Return a fixed set of boolean fields for every input.\n"+
                             io.compact(result)+"\n"+relay.clip(source,3000))
                elif value["matched"]==0 and reinvest.fits(cell,[1000,1600],7):
                    comparison,replay = explain(cell,order,grid,source,ref,put,infer,dispatch,observe,prompt)
                    if comparison:
                        prior = (comparison+"\nNo assignments passed. Locate the earliest "
                                 "operation at odds with the source, checking both accounts. "
                                 "Keep supported relations. Implement a corrected general "
                                 "validator for ALL inputs. Do not fit the sample.")
            elif progressive and turn==1:
                prior = ("\nReconstruct independently from the original order using a different "
                         "representation. Keep all conditions. Only use the listed operations.")
    # Never infer that an empty or unsupported grid proves G1 infeasible.
    return design.build(cell,order,current,integrate,put,infer,dispatch,mapping=notes)
