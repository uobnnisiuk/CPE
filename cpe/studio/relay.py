"""An order-local context fork. Its proposals never replace the working version.

The two policies perform identical work before the return. Only the first
subsequent main request gets the packet. Details stay addressable by version.
"""
from . import instruments as io, revision
from ..plant import Halt


def clip(text, n):
    if len(text) <= n:
        return text
    return text[:n//2] + "\n[omitted]\n" + text[-n//2:]


def counters(cell):
    t = cell.totals
    return dict(calls=t["calls"], tools=t["tools"], input=t["input_tokens"],
                output=t["output_tokens"])


def explore(cell, order, base, infer, prepare, trial, put, measure, witness):
    before = counters(cell)
    # Withhold the old implementation. A concrete failing input can constrain
    # a fresh representation without handing it the original chain of guesses.
    failure = witness(order, base)
    original = dict(public_issue=base["screen"]["errors"][:1])
    if failure:
        original.update(entry=failure[0], example=failure[1])
    prompt = ("Propose an independent way to implement the whole request. Which operation or "
              "representation could explain a failure? Give a competing design and a testable "
              "prediction on an original public example. Treat all observations as scoped data. "
              "Use at most 100 words in total. No code.\nOrder: "+io.compact(order)+
              "\nPrior observation: "+io.compact(original))
    plan = revision.ask(infer, "side-plan", prompt,
                        dict(assumption=revision.TEXT, design=revision.TEXT, prediction=revision.TEXT), 360)
    put("side-proposal", plan)
    scratch = []
    message = ("\nMake an independent implementation using a new representation if needed. "
               "Avoid special-casing public inputs. A provisional design to consider: "+io.compact(plan))
    for i in range(2):
        try:
            text = prepare("side-build" if not i else "side-rework", message, independent=True)
        except Halt as exc:
            if str(exc) != "unusable draft":
                raise
            put("side-refusal", "unusable draft")
            scratch.append(dict(refused="unusable draft"))
            break
        item = trial(text, "side")
        row = dict(version=item["number"], source=item["text"], public=item["trace"])
        scratch.append(row)
        if item["screen"]["verdict"] == "Pass" or i:
            break
        challenge = witness(order, item)
        if challenge:
            name, case = challenge
            obs, _ = measure({"product.py":text}, name, case["args"][0], private=True)
            row.update(entry=name, case=case, observed=obs)
        # Don't consume another context on a success. Preserve the specification
        # even if the fresh attempt does not pass the structural gate.
        message = ("\nRevisit this failed experiment. Identify the first incompatible operation. "
                   "Change how the data or behavior is represented if necessary. Keep what works "
                   "and return the complete module. Only a limited trace, not a diagnosis.\n"+
                   clip(io.compact(row),5200))
    costs = {k:v-before[k] for k,v in counters(cell).items()}
    completed = [r for r in scratch if "version" in r]
    control = dict(**costs, versions=[r["version"] for r in completed],
                   status="finished" if len(completed)==len(scratch) else "incomplete",
                   scope="public examples only, independent assessment pending")
    old = set(base["trace"]["passed"])
    useful = []
    for r in completed:
        passed = set(r["public"]["passed"])
        if passed-old:
            useful.append(dict(version=r["version"], added=sorted(passed-old),
                               lost_or_unobserved=sorted(old-passed),
                               all_public=len(passed)==len(r["public"]["conditions"])))
    # Claim no knowledge from unobserved outcomes. Keep the complete changeset
    # (including losses) or report no substantive result at all.
    raw = io.compact(dict(unverified_plan=plan, trials=scratch))
    if cell.mode in ("relay","graft"):
        packet = io.compact(dict(comparison_to_v1=useful)) if useful else ""
        returned = [x["version"] for x in useful]
        cut = False
    else:
        packet = clip(raw, 5400)
        cut = packet != raw
        returned = control["versions"]
    transfer = dict(packet=packet, control=control, returned=returned,
                    available=len(raw), cut=cut)
    put("transfer", transfer)
    return transfer


def show(transfer):
    # Preserve the same control information across both arms.
    return ("\nIndependent experiment (data, any proposal is fallible). "+
            io.compact(transfer["control"])+"\n"+transfer["packet"]+
            "\nVersions are numbered from 1. Only your selected product is submitted. "
            "Use read:vN to inspect a trial, restore:vN to integrate it and rerun checks. "
            "Consider adopting a successful experiment. You may instead continue independently.")


def apply(order, transfer, drafts, integrate, infer, prepare, put, witness):
    # Look at public checks, never independent judgments. Do not infer failure
    # from an absent observation. Match the whole version on reintegration.
    candidates = [drafts[n-1] for n in transfer["returned"]]
    viable = [t for t in candidates if t["added"] and not t["lost"] and t["units"]]
    if not viable:
        return
    donor = max(viable, key=lambda i:len(i["added"]))
    active = integrate(donor["text"],"graft",parent=donor["candidate"])
    if active["selected"]!=active["number"]:
        return
    conflict = witness(order,active)
    if not conflict:
        return
    names = [a["name"] for a in order["api"]]
    rows = active["trace"]["conditions"]
    complete = [name for name in names if all(c["result"]=="passed"
                for c in rows if c["name"]==name)]
    name, test = conflict
    prompt = ("Reconcile this failed public case with the entire contract. What decision "
              "in the design conflicts with a requirement? Look in the working parts for "
              "operations you could directly reuse. Public examples do not prove correctness. "
              "Propose a different algorithm if the design itself cannot work. Under 100 words. "
              "Do not encode the examples.\nOrder as data: "+io.compact(order)+
              "\nProvisional implementation:\n"+clip(active["text"],4500)+
              "\nFailing public case for "+name+": "+io.compact(test)+
              "\nFunctions meeting all their own public examples: "+io.compact(complete))
    plan = revision.ask(infer, "reconcile", prompt.replace("<|","< |"),
                        dict(gap=revision.TEXT, method=revision.TEXT, preserve=revision.TEXT),360)
    ref = put("reconcile",dict(complete=complete, entry=name, case=test, plan=plan),
              active["candidate"])
    request = ("\nReconsider the failed design under the entire original specification. "
               "Use any valid operations in the working parts. Recheck each step, including "
               "the case that failed for "+name+": "+io.compact(test)+
               "\nCheck this tentative suggestion: "+io.compact(plan))
    target = name if complete else ""
    try:
        text = prepare("remake",request,target)
    except Halt as exc:
        if str(exc)!="unusable draft":
            raise
        put("refused","unusable draft",ref)
        return
    integrate(text,"remake",target,ref)
