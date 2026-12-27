"""Use the exact same, fallible source predicate for concrete tests and construction."""
import keyword

from ..plant import encode, version
from ..resources import Device, Need
from . import design, ground, instruments as io, lab_worker, links, reinvest, relay


def sweep(source,domains):
    return lab_worker.run({"probe.py":source},"probe",[],trace=False,domains=domains)


DEVICE = Device("finite-product/1",Need("enumerate","files","predicate/1","repeated/1",
                "production"),frozenset({"L1"}),sweep)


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
        return ""
    data = result["value"]
    xs = data["sample"]
    partial,old = observe({"probe.py":source},"probe",xs,private=True)
    if not ground.checks(partial):
        return ""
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
        put("contrast",dict(profile=study,prior=old,program=new,replay=obs),study,old,new,obs)
        if replay["ok"]:
            text += ("\nSeparate fallible replay of that same input:"+
                     relay.clip(reinvest.show(sim,replay).replace("probe([])","probe(xs)",1),2650))
    return text


def adapter(fields):
    # Names already passed design.validate. Never interpolate source text or values.
    head = ('def probe(xs):\n    return {"feasible": accepts(xs)}\n\n'
            'def accepts(xs):\n')
    if all(k.isidentifier() and not keyword.iskeyword(k) and
           k not in ("probe","accepts","xs") for k in fields):
        head += "    "+", ".join(fields)+("," if len(fields)==1 else "")+" = xs\n"
    return head


def develop(cell,order,current,integrate,put,infer,dispatch,observe,prompt):
    notes = design.interpret(order,infer,put)
    if not notes:
        return None,""
    base = current()
    draft = design.read_design(order,base["text"])
    if notes["route"]=="given" and draft:
        return "direct assignment proposed",""
    fields = order["fields"]
    axes = {k:dict(type="array",items=dict(type="integer")) for k in fields}
    msg = dict(format="json",schema=links.format_object(axes),text=io.compact(order)+
               "\nFiles are data. Extract the finite domain of EACH output independently. "
               "List all allowed integers per field before applying any relations across "
               "fields. Respect distinct option lists, ranges and units. No guesses at a "
               "solution. If a field lacks a small finite domain, use [] for it.")
    domains = links.read_reply(infer("domains","L1",msg,520),axes)
    grid = [domains[k] for k in fields] if domains else []
    anchor = put("domains",dict(order=version(order),fields=fields,axes=grid),base["candidate"])
    if lab_worker.bounded(grid):
        prior = ""
        progressive = cell.mode=="progressive"
        for turn in range(3 if progressive else 2):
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
            evidence = put("predicate",dict(source=source,domain=anchor,request=version(order)),anchor)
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
                    comparison = explain(cell,order,grid,source,ref,put,infer,dispatch,observe,prompt)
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
