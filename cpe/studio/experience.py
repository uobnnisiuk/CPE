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


def _review(order, draft, diagnostic, review, card):
    from .instruments import brief, compact
    return (brief(order)+"\nAudit the draft below, do not write a product yet.\n"+draft
            +"\nChecks: "+compact(diagnostic)[:570]+"\nUntrusted suggestion and observations: "+compact(review)[:1350]
            +"\n"+card["advice"]+" Ignore speculative constraints. Comparing against the original request,"
            " KEEP if correct. PATCH only a demonstrated omission or defect. RETHINK if the approach itself is wrong.")


def deliberate(order, draft, diagnostic, review, card):
    text = _review(order, draft, diagnostic, review, card)
    text += " Give a brief specific editing instruction or justification. No code."
    return dict(format="json", text=text, schema=dict(type="object", required=["action", "instruction"],
                properties=dict(action=dict(type="string", enum=["KEEP","PATCH","RETHINK"]),
                                instruction=dict(type="string")), additionalProperties=False))


def choice(obj):
    require(type(obj) is dict and obj.keys() == {"action", "instruction"}
            and obj["action"] in ("KEEP","PATCH","RETHINK") and type(obj["instruction"]) is str
            and 0 < len(obj["instruction"].strip()) <= 640 and "<|" not in obj["instruction"], "invalid route")
    return obj


def frame(order, card):
    from .instruments import investigation
    message = investigation(order, "", True, card["advice"])
    message["text"] += (" Probe the weakest assumption BEFORE writing. Ask what could make a plausible answer false."
                        " Treat the attached material as fallible. Be brief.")
    return message


def commission(lead):
    # The observation can refute an assumption but cannot license a new requirement.
    from .instruments import compact
    return ("\nInvestigation of a possible pitfall (verify independently): "+compact(lead)[:1200]+
            "\nAnswer every part of the request directly. Reconstruct the conclusion from the original constraints."
            " Show why it holds. Prefer primary evidence to unsupported assertions. Do not add requirements."
            " Return only the requested product, within 200 tokens.")


def route(order, draft, diagnostic, review, card):
    text = _review(order, draft, diagnostic, review, card)
    text += (" If the conclusion lacks justification or the requested outcome is missing,"
             " choose PATCH. Return only the action in JSON.")
    choices = dict(type="string", enum=["KEEP", "PATCH", "RETHINK"])
    return dict(format="json", text=text, schema=dict(type="object", required=["action"],
                additionalProperties=False, properties=dict(action=choices)))


def action(response):
    require(type(response) is dict and response.keys() == {"action"} and
            response["action"] in ("KEEP", "PATCH", "RETHINK"), "invalid route")
    return response
