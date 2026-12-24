"""Reviewed method cards. No prior examples, product text or votes in model input."""
from ..plant import require

ORIGIN = "09abe8b9ca18951e5f4c33cdd93313f0268ecf92b474ee390a3aa298e158eee5"
PRESERVE = "preserve/1"
COVER = "coverage/1"
APPROVED = (PRESERVE, COVER)  # Installation approval for research, revocable at a new source revision.
CARDS = {
    PRESERVE: "Try to falsify an assumption about what must stay unchanged. Test a nearby case unaffected by the requested change.",
    COVER: "Check what the reader must be able to decide or do. Seek a limiting fact. Separate evidence, recommendations and obligations."
}


def signals(report):
    """IMP derives candidate card IDs only, never publishes them."""
    found = set()
    for rows in report["arms"].values():
        for row in rows.values():
            grades = row["grades"]
            if not grades:
                continue
            first, last = grades["first"], grades["current"]
            if first["passed"] and not last["passed"] and first["product"] != last["product"]:
                found.add(PRESERVE)
            if last["votes"] == [False, False]:
                found.add(COVER)
    return sorted(found)


def recall(has_baseline):
    method = PRESERVE if has_baseline else COVER
    require(method in APPROVED, "withdrawn method")
    return dict(method=method, origin=ORIGIN, advice=CARDS[method])


def deliberate(order, draft, diagnostic, review, card):
    from .instruments import brief, compact
    text = (brief(order)+"\nAudit the draft below, do not write a product yet.\n"+draft
            +"\nChecks: "+compact(diagnostic)[:570]+"\nUntrusted suggestion and observations: "+compact(review)[:1350]
            +"\n"+card["advice"]+" Ignore speculative constraints. Comparing against the original request,"
            " KEEP if correct. PATCH only a demonstrated omission or defect. RETHINK if the approach itself is wrong."
            " Give a brief specific editing instruction or justification. No code.")
    return dict(format="json", text=text, schema=dict(type="object", required=["action", "instruction"],
                properties=dict(action=dict(type="string", enum=["KEEP","PATCH","RETHINK"]),
                                instruction=dict(type="string")), additionalProperties=False))


def choice(obj):
    require(type(obj) is dict and obj.keys() == {"action", "instruction"}
            and obj["action"] in ("KEEP","PATCH","RETHINK") and type(obj["instruction"]) is str
            and 0 < len(obj["instruction"].strip()) <= 640 and "<|" not in obj["instruction"], "invalid route")
    return obj
