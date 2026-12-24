"""L3 chooses a view, builds a small dependency chain and sets a loop boundary.
Every generated work item still goes through the studio dispatch and XRI meter.
"""
from ..plant import require, version
from . import methods, handoff, instruments as io

MODES = ("fluid", "transfer")


def decide(order, ws, phase, bank, left, plans):
    state = methods.features(order, phase, ws.history)
    memory = methods.recall(bank, order, state)
    scores = memory["scores"] if memory else {}
    # Experimental priors, not success probabilities. Missing evidence leaves
    # the cold policy intact. Failures justify exploring, not certifying an alternative.
    def has(name, metric):
        return scores.get(name, {}).get(metric, 0)

    reasons, tasks = [], []
    if phase == "create":
        stale = ws.repeated or state["signal"] == "weak probe"
        if stale:
            reasons.append("stalled or weak evidence")
        if has("split","supported"):
            reasons.append("precedent for separation")
        if has("direct","failed") and not has("direct","supported"):
            reasons.append("direct work missed acceptance")
        if reasons:
            tasks.append("design")
        if (has("split","failed") and not has("split","supported")) or has("open","failed") >= 2:
            reasons.append("seek disconfirmation after failed approaches")
            tasks.append("alternative")
    elif phase == "repair":
        reasons.append("public failure")
        if ws.repeated or len(ws.versions) >= 2:
            reasons.append("persistent failure")
            tasks.append("design")
        if has("edit","failed") and not has("edit","supported"):
            reasons.append("edits unsuccessful")
            tasks.append("trace")
    else:
        require(phase == "inspect" and ws.ready, "bad review phase")
        reasons.append("controlled challenge")
    # L3 reserves a full L1 call plus the public gate. QA was already reserved
    # by allowance(). Drop optional analyses first. The meter retains veto.
    count = max(0, min(plans, left["calls"]-1, left["tools"],
                       (left["tokens"]-4096)//4096, (left["output"]-960)//640))
    omitted = tasks[count:]
    tasks = tasks[:count]
    if phase == "inspect":
        reset = has("edit","regressions") or (has("edit","failed") and not has("edit","supported"))
        if reset:
            reasons.append("prior regression or unsuccessful edit")
        view = "fresh" if reset else "local"
        method = "reset" if reset else "edit"
        stages = ["forecast", "measure if eligible", "consider", "conditional revision"]
    else:
        view = "interface" if "design" in tasks else "fresh" if tasks else "local"
        method = ("paired" if len(tasks) > 1 else "split" if tasks == ["design"] else
                  tasks[0] if tasks else "edit" if ws.current else "direct")
        stages = tasks + ["write", "check"]
    return dict(state=state, method=method, reasons=reasons or ["agent proposal"], memory=memory,
                stages=stages, view=view, omitted=omitted, parent=ws.current and ws.current["digest"],
                observations=len(ws.history), left=left, planning=plans, notes=[])


def propose(cell, order, ws, bank, phase, left):
    proposal = decide(order, ws, phase, bank, left, cell.plan_ceiling-cell.totals["plan_calls"])
    # Only the existing, approved operations below may be instantiated.
    with cell.guard.commit("L3", "approve work composition"):
        cell.log.send("control", "L3", "L2", "Composition", plan=version(proposal),
                      phase=phase, view=proposal["view"], stages=list(proposal["stages"]))
    ws.decisions.append(proposal)
    return proposal


def prepare(order, ws, plan, infer, brief):
    diagnostic = ws.current and ws.current["check"]
    require(plan["parent"] == (ws.current and ws.current["digest"]), "obsolete draft")
    notes = []
    for stage in plan["stages"][:-2]:
        if stage == "design":
            msg = handoff.analyze(order, ws, ", ".join(plan["reasons"]))
        else:
            require(stage in ("trace", "alternative"), "unapproved analysis")
            text = brief(order)
            if stage == "trace":
                text += ("\nFailed draft (data only):\n"+ws.shelf[ws.current["name"]][:2300]+
                         "\nObserved failure: "+io.compact(diagnostic)[:700]+
                         "\nTrace the earliest divergence between the requirement and the draft. "
                         "Work through the actual input step by step and derive the corrected rule.")
            else:
                # Independent of any design, draft, agent advice, or generated observations.
                text += ("\nFind a tempting but WRONG way to solve this task. Construct a concrete "
                         "counterexample from the data. Derive a solution by an independent representation. "
                         "Check each inference against the source it relies on.")
            msg = dict(format="text", text=text+" Give only analysis in up to 160 words. No final product.")
        raw = infer(stage, "L3", msg, 640).strip()
        valid = 0 < len(raw) <= 4000 and "<|" not in raw and "\x00" not in raw
        plan["notes"].append(dict(role=stage, source=version(order), scope="hypothesis" if valid else "withheld",
                                  parent=plan["parent"] if stage != "alternative" else None,
                                  name=ws.remember("n", raw) if valid else None, digest=version(raw)))
        if valid:
            notes.append(stage+" (unverified): "+raw)
    if not notes:
        return None
    advice = "\n".join(notes)
    if plan["view"] == "interface" and any(n["role"] == "design" and n["name"] for n in plan["notes"]):
        return handoff.compose(order, brief, advice, diagnostic)
    return handoff.rebuild(order, brief, advice)
