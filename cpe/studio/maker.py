"""Short commissioning decisions. Keep open-ended reasoning separate from actuation."""
from . import links, session


def commission(order, infer):
    prose = order["kind"] == "writing"
    if prose:
        # Source references must survive generation even when the model has no outline.
        return dict(route="outline", plan="Write a small number of vivid, informative sentences. "
                    "Keep source-specific details and exact qualifications. "
                    "Name the subject and audience-relevant setting from the sources. "
                    "Avoid redundant lines and unsupported assumptions.")
    routes = ["enumerate","calculate","derive"]
    text = (session.brief(order)+"\nChoose the useful working method. Enumerate to solve any "
            "small finite counting, possibility, guarantee or extreme-value question, or to find "
            "a counterexample. Calculate for other numeric checks. Derive only for pure symbolic reasoning. "
            "Return just the decision.")
    columns = dict(method=dict(type="string",enum=routes))
    reply = infer("commission","L3",dict(format="json",text=text,schema=links.format_object(columns)),40)
    proposal = links.read_reply(reply,columns)
    method = proposal["method"] if proposal and proposal["method"] in routes else "derive"
    if method == "derive":
        return dict(route="direct",plan="Derive from the premises. Seek a counterexample to each implication.")
    if method == "enumerate":
        plan = ("Represent each legal example as a tuple of counts. Loop over all possible values "
                "of each independent variable including endpoints. Test the exact condition on the "
                "whole example. To prove a guarantee, maximize the size of a FAILURE and keep an "
                "actual failing witness. Otherwise find the requested extremum or counterexample. "
                "Return a small labelled dict with the result AND the witness using a list. "
                "Check integer counts, avoid randomness and don't assume a claimed number.")
    else:
        plan = ("Calculate from the givens. Keep exact arithmetic and name intermediate quantities. "
                "Return a small labelled dict including evidence for the conclusion.")
    return dict(route="compute",plan=plan,method=method)


def advice(order, text):
    # The authoring envelope is narrower than the technical gate and cannot bypass it.
    if order["kind"] != "writing":
        return ""
    words = sum(len(line.partition("[")[0].split()) for line in text.splitlines())
    if not 45 <= words <= 90:
        return (f"The previous draft was {words} words excluding references. Rewrite for 60-75 "
                "words unless stricter. Remove repeated ideas without losing any unique details.")
    return ""


def bind(raw):
    """Expose a zero-input routine. The existing worker needs one isolated, unused parameter."""
    header = "def trial():\n"
    body = raw.lstrip()[len(header):] if raw.lstrip().startswith(header) else raw
    if "_adapter_input" in body:
        return ""
    return "def trial(_adapter_input):\n"+body


def sentence_count(order, text):
    board = text["schema"]["properties"]["lines"]
    board.update(minItems=2,maxItems=6)
    text["text"] += ("\nPlan the space. Prefer about four sentences, 12-18 words each. "
                      "Open with a concrete detail. Make each sentence do a different job. "
                      "Make exceptions precise. Finish when all important details have been covered.")
    return text
