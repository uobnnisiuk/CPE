"""Scrutinize a shared quantity without transmitting its forecast to the experiment."""
import math

from ..plant import require, version
from . import amend, compose, dependencies, instruments as io, links, prototypes, quantity, session
from .work import content

MODES = ("deduce","recount","align","ladder")


def questions(order,infer):
    fields = dict(jobs=dict(type="array",minItems=2,maxItems=4,items=dict(type="string")))
    msg = dict(format="json",schema=links.format_object(fields),
               text=order["request"]+"\nBreak the required reasoning into 2 to 4 distinct "
                    "questions, in order. Include the justification the reader needs. "
                    "State only the questions, without guesses or answers.")
    raw = links.read_reply(infer("questions","L1",msg,190),fields)
    jobs = raw and raw["jobs"]
    if (type(jobs) is list and 2<=len(jobs)<=4 and all(compose.clean(v,300) for v in jobs)
            and len(set(jobs))==len(jobs)):
        return {f"q{i}":v for i,v in enumerate(jobs,1)}
    return {"q1":order["request"]}


def predict(order,jobs,infer):
    fields = dict(quantity=dict(type="string"),unit=dict(type="string"),
                  rule=dict(type="string"),prediction=dict(type="number"),
                  applies=dict(type="array",minItems=0,maxItems=len(jobs),
                               items=dict(type="string",enum=list(jobs))))
    text = (session.brief(order)+"\nReasoning jobs: "+io.compact(jobs)+
            "\nChoose one computable quantity whose value influences several answers. "
            "Define what to measure under which conditions, without including your answer "
            "in the definition. Give its unit, your derivation in 50 words or less, "
            "your numerical prediction, and the IDs of the jobs affected. "
            "If nothing is shared leave applies empty.")
    obj = links.read_reply(infer("estimate","L1",dict(format="json",schema=links.format_object(fields),
                                                       text=text),320),fields)
    if not obj or not all(compose.clean(obj[k],540) for k in ("quantity","rule","unit")):
        return None
    x, affected = obj["prediction"],obj["applies"]
    if (type(x) not in (float,int) or not -1e20<x<1e20 or type(affected) is not list
            or not affected or not all(type(k) is str and k in jobs for k in affected)):
        return None
    return dict(obj,applies=list(dict.fromkeys(affected)))


def counter(order,target,infer):
    """Only a definition is shared across derivations. It too could be mistaken."""
    fields = links.format_object(dict(name=dict(type="string"),expression=dict(type="string")))
    schema = links.format_object(dict(steps=dict(type="array",minItems=1,maxItems=8,items=fields)))
    text = (io.compact(order)+"\nIndependently compute this target from the original data: "+
            io.compact(target)+"\nDerive from scratch. Write up to eight steps, using short Python "
            "names, numbers, earlier names, parentheses and + - * / // %. "
            "No functions or prose. The last expression must calculate the target in the given unit.")
    raw = infer("derive","L1",dict(format="json",text=text,schema=schema),390)
    return amend.formula(raw)


def contrast(program,report,proposal):
    """A numerical discrepancy is reason to reopen a question, never a proof of either side."""
    if report["status"]!="recorded":
        return "unavailable"
    # The ledger may sort object keys. Read execution order from the compiled proposal.
    assignments = [row.split(" = ",1) for row in program.splitlines()[1:-1]]
    key,expr = assignments[-1]
    if not any(op in expr for op in (" + "," - "," * "," / "," // "," % ")):
        return "no calculation"
    x = report["payload"][key.strip()]
    if not -1e20<x<1e20:
        return "out of range"
    return ("agreement" if math.isclose(x,proposal["prediction"],rel_tol=1e-8,abs_tol=1e-10)
            else "disagreement")


def compose_part(order,task,context,infer):
    text = (session.brief(order)+"\nWrite only the part answering this question: "+task+
            "\nExplain from the original givens. Include essential calculations. Write "
            "one or two publishable sentences in under 40 words, no heading.")
    if context:
        text += ("\nCheck this tentative reasoning against the originals. It may be incorrect. "
                 "Resolve any discrepancies yourself. "+io.compact(context))
    msg = dict(format="text",text=text)
    raw = infer("reason","L1",msg,200)
    return dict(text=content(raw,order),prompt=version(msg))


def develop(cell,order,book,ws,graph,root,infer,dispatch):
    require(order["kind"]=="argument" and len(book) in (1,2),"argument scope")
    if len(book)==2:
        kept = book[book[-1]["selected"]-1]
        msg = dict(format="text",text=session.brief(order)+"\nCurrent answer (fallible):\n"+
                   kept["text"][:2100]+"\nRe-evaluate against the original givens. Resolve contradictions, "
                   "complete any missing reasoning and return one concise final answer.")
        plan = dict(action="integrate",retained=kept["candidate"])
        dispatch("commission","L3",lambda:kept["candidate"],plan)
        body = content(infer("polish","L1",msg,560),order)
        parents = [root,kept["candidate"]]
        slots = {}
    else:
        jobs = questions(order,infer)
        q = dispatch("commission","L3",lambda:graph.put("questions",jobs,[root],
                     scope="proposed reasoning jobs only"),[root,jobs])
        proposal = predict(order,jobs,infer)
        h = dependencies.register(graph,root,order,proposal,q)
        slots = {}

        def make(key,ref):
            context = graph.get(ref)["value"] if ref else None
            if cell.mode=="align" and ref and ref!=h:
                piece = quantity.revise(order,jobs[key],context,infer)
            else:
                piece = compose_part(order,jobs[key],context,infer)
            return graph.put("part",dict(piece,slot=key,references=[ref] if ref else []),
                             [root,q]+([ref] if ref else []),scope="provisional argument")
        for key in jobs:
            slots[key] = make(key,h if proposal and key in proposal["applies"] else None)
        plan = dict(action="reason",hypothesis=h,original=dict(slots),status="unshared" if not h else "proposed")
        if h and cell.mode in ("recount","align"):
            target = {k:proposal[k] for k in ("quantity","unit")}
            point = graph.put("target",target,[root,q],scope="definition may be ambiguous")
            program = counter(order,target,infer)
            tool = graph.put("experiment",program,[point],scope="independent calculation proposal")
            report = dispatch("measure","L1",lambda:cell.tool("L1",prototypes.DEVICE.spec,
                              order,program),[root,tool])
            require(report["contract"]==version(order) and report["artifact"]==version(program),
                    "wrong calculation")
            observed = graph.put("measurement",report,[tool],scope="repeatability only")
            if cell.mode=="align":
                mapping = quantity.identify(order,target,program,report,infer)
                binding_id = graph.put("binding",mapping,[observed],scope="proposed meaning only")
                plan.update(binding=binding_id)
                status = quantity.compare(mapping,proposal)
            else:
                status = contrast(program,report,proposal)
            plan.update(status=status,measurement=observed)
            if status=="disagreement":
                def suspend():
                    graph.withdraw(h,"conflicting calculations; interpretation unresolved")
                    return graph.withdrawals[-1]
                dispatch("withdraw","L3",suspend,[h,observed])
                if cell.mode=="align":
                    evidence = {k:mapping[k] for k in ("target","field","trace")}
                    supporting = binding_id
                else:
                    evidence = dict(target=target,method=program,observations=report["payload"])
                    supporting = observed
                reconsider = graph.put("alternative",evidence,[supporting],
                                       scope="test applicability; previous answer withheld")
                for key in jobs:
                    if key in proposal["applies"]:
                        slots[key] = make(key,reconsider)
                plan.update(reconsider=reconsider)
        parents = [q,*slots.values()]
        if cell.mode=="align" and plan["status"]=="disagreement":
            parts = [graph.get(s)["value"]["text"] for s in slots.values()]
            body,msg = quantity.combine(order,evidence,parts,infer)
            parents.append(reconsider)
            plan["synthesis"] = version(msg)
        else:
            body = content("\n".join(graph.get(s)["value"]["text"].strip() for s in slots.values()),order)
            msg = dict(slots=slots)
    binding = dict(output=version(body),slots=slots)
    assembly = dispatch("assemble","L1",lambda:graph.put("assembly",binding,parents,
                        scope="provisional product"),[parents,binding])
    return body,msg,dict(finding=plan,origin=None,lease=None,refs=[],slots=slots,assembly=assembly)
