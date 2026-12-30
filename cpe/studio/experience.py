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


# Reviewed research advice only. See docs/e192-protocol.md for sources and limits.
# Keep separate from automatic IMP signals for the earlier reading experiments.
SCAN = {
    "method": "guarded-scan/1",
    "origin": ["https://www.w3.org/TR/2015/REC-scxml-20150901/#transition",
               "https://docs.python.org/3.12/library/itertools.html#itertools.accumulate"],
    "scope": "library/dag/1",
    "advice": ("Method for a sequence with state, if applicable. Identify one event "
               "and the boundary of the whole run. Initialize state once per run. "
               "For each event, test guards on the specified state, apply the selected "
               "transition once and carry the result forward. A group can contain several "
               "events. A group boundary alone need not reset state. Derive summaries "
               "from the same history. When calling another function, pass the history "
               "it needs. Use only the rules and interfaces in the request.")
}
SCAN_REVIEW = "52caf0bcbef3c046c3e318d3ac850add8b21c059f59e90ffbc5240b92c52ce29"


def prepared(order):
    from ..plant import version
    require(SCAN_REVIEW and version(SCAN) == SCAN_REVIEW, "unapproved preparation")
    require(order["kind"] == "library" and order.get("linkage") == "dag/1", "method scope")
    return dict(SCAN, origin=list(SCAN["origin"]), revision=SCAN_REVIEW)


def advise(card, message):
    return dict(message, text=card["advice"]+"\n"+message["text"]) if card else message


# Section B only. Reviewed synthesis, not a rule of any order (docs/e221-protocol.md).
VERIFY = {
    "method": "reference-check/1",
    "origin": ["https://hypothesis.readthedocs.io/en/latest/stateful.html",
               "https://hypothesis.readthedocs.io/en/latest/reference/api.html",
               "https://lamport.azurewebsites.net/tla/tutorial/session11-2.html"],
    "scope": "library/dag/1",
    "advice": ("General method, if applicable. Choose one observable property that could "
               "falsify the design. Work from the rules with a small independent model. "
               "Begin at the specified initial state. Retain what can affect future answers. "
               "For each event distinguish effects local to its target from changes that "
               "apply even without direct action. Derive the observation at the required "
               "instant. Interchanging identities is valid only if all relevant rules "
               "respect that symmetry. Compare legal traces and reduce a disagreement "
               "to a short failing sequence. Check the model too before blaming the product.")
}
VERIFY_REVIEW = "37506fd66f6eddbfed51b13f3a9405c19291d1d9aa94e47b3e061bfba9e50c02"


def verification(order):
    from ..plant import version
    require(version(VERIFY) == VERIFY_REVIEW, "unapproved verification advice")
    require(order["kind"] == "library" and order.get("linkage") == "dag/1", "method scope")
    return dict(VERIFY, origin=list(VERIFY["origin"]), revision=VERIFY_REVIEW)


def rechecked(order):
    """E223. Correct the symmetry citation without changing model-visible text."""
    from ..plant import version
    original = verification(order)
    card = dict(VERIFY, method="reference-check/2", origin=original["origin"][:2]+[
        "https://tla.msr-inria.inria.fr/tlatoolbox/doc/model/model-values.html"])
    approved = "fddca505bc46ac84676099bf82d54c3566eac1fcd7637a662ab405e6900285ee"
    require(version(card)==approved,"unapproved revision")
    return dict(card, revision=approved)
