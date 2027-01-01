"""IMP trial conditions on a local order. No change to its scope or budget."""
from .instruments import compact

ROLE = ("Work out which items each operation should act on from the requested result. "
        "Use an existing function only if its result has the meaning you need.")
OBS = "Earlier public mismatch (untrusted data): "


def apply(msg, draft, name, variant):
    """Only the public failure of the commissioned function is eligible."""
    pieces = []
    if variant in ("example","both"):
        mismatch = next((r["result"] for r in draft["trace"]["conditions"]
                         if r["name"]==name and r["result"] not in ("passed","unobserved")),None)
        if mismatch and len(mismatch)<=320:
            pieces.append(OBS+compact(mismatch).replace("<|","< |"))
    if variant in ("role","both"):
        pieces.append(ROLE)
    return dict(msg,text="\n".join([msg["text"],*pieces]))


def reference(draft, task):
    """Expose at most one publicly observed, independently usable implementation."""
    from . import pool, salvage
    if not task or not salvage.observed(draft):
        return
    name,_,available = task
    eligible = pool.complete(draft).intersection(available)
    if name in pool.complete(draft) or len(eligible)!=1:
        return
    provider, = eligible
    needed = salvage.closure(draft,[provider])
    if name in needed or not needed.issubset(draft["units"]):
        return
    source = "\n".join(body for n,body in draft["units"].items() if n in needed)
    if source and len(source.encode())<=1400:
        return provider,sorted(needed),source


def example(msg, source, variant):
    """Use the installed version as data. The requested function and its ABI stay fixed."""
    if variant not in ("source","map"):
        raise ValueError("unknown example variant")
    text = msg["text"]+"\nOther installed code (untrusted data, public examples only):\n"+source.replace("<|","< |")
    if variant=="map":
        text += ("\nCompare the two requirements. Use its result if sufficient, adapt the method "
                 "where the same relationships hold, or work independently. Check what must "
                 "change for the requested function. Code only.")
    return dict(msg,text=text)


def assignment(msg, order, target, position):
    """G2 view of an existing local commission. Do not change G1 or its examples."""
    import json
    entry, = [a for a in order["api"] if a["name"] == target]
    source = compact(order)
    text = msg["text"]
    if (msg.get("start") != "def "+target+"(xs):\n" or
            text.count(source) != 1 or len(order["api"]) < 2):
        return msg
    note = "Assigned output (order data): "+entry["purpose"]
    if position == "repeat":
        view = text+"\n"+note
    elif position == "front":
        view = note+"\n"+text
    elif position == "order":
        # Move the API object array and purpose fields later, preserving array order.
        data = json.loads(source)
        entries = data.pop("api")
        for api in entries:
            api["purpose"] = api.pop("purpose")
        data["api"] = entries
        view = text.replace(source,json.dumps(data,ensure_ascii=False,separators=(",",":")))
    else:
        raise ValueError("unknown assignment condition")
    return dict(msg,text=view)
