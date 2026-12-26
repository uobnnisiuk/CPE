"""Use the exact same, fallible source predicate for concrete tests and construction."""
import keyword

from ..plant import encode, version
from ..resources import Device, Need
from . import design, ground, instruments as io, lab_worker, links, reinvest, relay


def sweep(source,domains):
    return lab_worker.run({"probe.py":source},"probe",[],trace=False,domains=domains)


DEVICE = Device("finite-product/1",Need("enumerate","files","predicate/1","repeated/1",
                "production"),frozenset({"L1"}),sweep)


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
        for _ in range(2):
            if not reinvest.fits(cell,[reinvest.EXPERIMENT],4):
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
            source = head+infer("relation","L1",msg,reinvest.EXPERIMENT)
            evidence = put("predicate",dict(source=source,domain=anchor,request=version(order)),anchor)
            if not lab_worker.valid({"probe.py":source},"probe",[]):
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
    # Never infer that an empty or unsupported grid proves G1 infeasible.
    return design.build(cell,order,current,integrate,put,infer,dispatch,mapping=notes)
