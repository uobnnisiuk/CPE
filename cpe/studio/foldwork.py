"""Reuse a state model while there is evidence to revise it. G3 never grants acceptance."""
from ..plant import Halt
from . import bindings, construct, links, pool, reinvest
from .instruments import compact
from .work import content


def revision(order,model,screen,adapter=bindings):
    # Leave the full original public examples visible. Only observed discrepancies
    # belong here. The cause and the first wrong state must still be inferred.
    text = adapter.template(order)
    text += ("Current blocks: "+compact(model)+"\nObserved failures: "+compact(screen["errors"][:3])[:1250]+
             "\nLocate the first divergence from the request. Choose the block that causes it "
             "and supply its complete replacement. Other blocks run unchanged. Preserve working "
             "behavior. Use Python statements only. No comments, return, functions or strings. "
             "Use spaces for indentation and escaped newlines.")
    return dict(format="json",text=text.replace("<|","< |"),schema=links.format_object(dict(
        slot=dict(type="string",enum=list(adapter.KEYS)),replacement=dict(type="string"))))


def update(model,reply,adapter=bindings):
    change = links.read_reply(reply,("slot","replacement"))
    if change and change["slot"] in adapter.KEYS and type(change["replacement"]) is str:
        slot = change["slot"]
        return slot,dict(model,**{slot:change["replacement"]})
    return "",None


def develop(cell,order,drafts,current,put,integrate,infer,observe,adapter=bindings):
    base,model = current(),None
    while base["screen"]["verdict"]!="Pass" and reinvest.fits(cell,[1600],1):
        if model is None:
            msg = adapter.prompt(order)
            slot = "all"
            model = adapter.parse(order,infer("scan","L1",msg,1600))
        else:
            msg = revision(order,model,base["screen"],adapter)
            slot,model = update(model,infer("change-scan","L1",msg,1600),adapter)
        source = adapter.render(order,model)
        if source:
            try:
                source = content(source,order)
            except Halt as exc:
                if str(exc)!="unusable draft":
                    raise
                source = None
        status = "invalid" if not source else "repeat" if any(d["text"]==source for d in drafts) else "test"
        ref = put("scan",dict(call=cell.totals["calls"],base=base["number"],slot=slot,
                              model=model,status=status),base["decision"])
        if status!="test":
            break
        retained = current()
        proposal = integrate(source,"scan",parent=ref)
        if proposal["screen"]["verdict"]=="Pass":
            return "public examples met"
        if adapter is pool and reinvest.fits(cell,[],1):
            source = pool.combine(order,retained,proposal)
            if source and len(source.encode())<=16000 and not any(source==d["text"] for d in drafts):
                record = put("combination",dict(base=retained["number"],donor=proposal["number"]),
                             retained["decision"],proposal["decision"])
                combined = integrate(source,"combination",parent=record)
                if combined["screen"]["verdict"]=="Pass":
                    return "public examples met"
                break
        if slot!="all":
            gained = set(proposal["trace"]["passed"])-set(base["trace"]["passed"])
            recovered = bool(proposal["units"]) and not base["units"]
            if not (gained or recovered):
                break
        # A rejected fork may teach us something without displacing the retained draft.
        base = proposal
    return construct.replicate(cell,order,current,put,integrate,infer,observe)
