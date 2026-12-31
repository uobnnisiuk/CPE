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
