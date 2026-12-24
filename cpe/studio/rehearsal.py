"""Re-open an argument with an experiment derived from a previous observation."""
import re

from ..plant import encode, require, version
from ..resources import Device, Need
from . import compose, differential, instruments as io, session
from .lineage import Lineage
from .work import content


def window(order, observation):
    """A frontier is an experimental lead, not an optimum or a certified bound."""
    values = observation.get("result")
    if (observation.get("status") != "observed" or type(values) is not list
            or len(values) < 2 or not all(type(x) is int and 0 <= x <= 120 for x in values)
            or values != sorted(set(values))):
        return []
    pivot = values[-1]
    context = " ".join([order["request"], *order["files"].values()])
    literals = [int(s) for s in re.findall(r"\b[0-9]{1,3}\b", context) if int(s) <= 128]
    return list(dict.fromkeys([pivot, *range(pivot + 1, pivot + 9),
                               *values[-3:-1], *literals]))[:16]


def vary(program, points):
    require(type(points) is list and 1 <= len(points) <= 16 and
            all(type(n) is int and 0 <= n <= 128 for n in points)
            and len(set(points)) == len(points), "outside sampling contract")
    spec = dict(name="trial", args=["xs"], uses=[], probes=[[n] for n in points])
    a, b = [differential._observe(program, spec) for _ in range(2)]
    report = dict(program=version(program), points=points, runs=2,
                  scope="sampled outputs of a proposed model only")
    rows, error = a
    if error or encode(a) != encode(b) or any("error" in row for row in rows):
        return dict(report, status="unavailable", reason=error or "unstable or incomplete")
    outputs = [r["value"] for r in rows]
    if len({version(x) for x in outputs}) < 2 or len(io.compact(outputs)) > 900:
        return dict(report, status="unavailable", reason="constant or too large")
    return dict(report, status="observed", pairs=[list(p) for p in zip(points, outputs, strict=True)])


VARY = Device("rehearse/1", Need("vary", "sandbox", "trial+points/1",
                                "observations/1", "production"), frozenset({"L1"}), vary)


def route(cell, ws, action):
    cell.log.send("control","L3","L2","Route",proposal=dict(action=action),
                  budget=session.allowance(cell),state=version(ws.__dict__))


def evidence(ws):
    """Only pass complete, replay-bound observations. Never relay a predicted prose answer."""
    for step in reversed(ws.history):
        if step["operation"] != "enumerate":
            continue
        obs = step["observation"]
        src = ws.shelf[step["detail"]]
        require(version(src) == obs["source"], "detached scratch output")
        if (obs["status"] == "observed" and type(obs["result"]) in (int, float, list, dict)
                and len(src) <= 1800):
            return src, obs
    return None


def investigate(cell, order, ws, graph, root, infer, dispatch):
    previous = evidence(ws)
    if not previous:
        return [], ""
    program, obs = previous
    origin = graph.put("measurement", dict(source=program, observation=obs), [root],
                       scope="repeatable calculation only")
    handoff = ("\nAn earlier experiment on this order, with its exact result. Its interpretation "
               "is open. Check the predicate and its bounds against the files:\n"+program+
               "\nObserved return: "+io.compact(obs["result"]))
    points = window(order, obs)
    if not points:
        return [origin], handoff
    route(cell, ws, "sample frontier")
    inputs = graph.put("design", points, [origin], scope="points to investigate around last value")
    prompt = (session.brief(order)+handoff+
              "\nTry the inverse question. Write Python for ONE integer target n. Reconstruct "
              "a concrete witness from the ORIGINAL givens for that n when possible. For example, "
              "for an attainable total return a list of counts in the same order as the given "
              "quantities, else return None. Test all allowed choices. Use integer arithmetic. "
              "Do not assume any proposed answer. n is already supplied. No imports or helpers. "
              "Complete the body only. Use simple loops and range.")
    header = "def trial(xs):\n    n = xs[0]\n"
    raw = infer("reconstruct", "L1", dict(format="python", start=header, text=prompt), 420)
    attempt = raw if raw.startswith(header) else header+raw
    if not compose.clean(attempt, 1550):
        return [origin], handoff
    result = dispatch("vary", "L1", lambda: cell.tool("L1", VARY.spec, attempt, points),
                      [attempt, points])
    ws.record("vary", ws.remember("p", attempt), result)
    ref = graph.put("probe", dict(source=attempt,observation=result), [inputs],
                    scope="finite local measurements, not a proof")
    if result["status"] != "observed":
        if cell.mode == "capture":
            from . import witnesses
            route(cell, ws, "recover from prior computation")
            def run(source, sample):
                return dispatch("capture","L1",lambda:cell.tool("L1",VARY.spec,source,sample),
                                [source,sample])
            attempt = witnesses.recover(program, obs, points, run)
            if attempt:
                ws.record("capture", ws.remember("p", attempt["source"]), attempt["observation"])
                recovered = graph.put("witnesses",attempt,[origin,ref],scope="matched finite traces")
                if attempt["usable"]:
                    return [origin,recovered], witnesses.display(attempt,obs)
        return [origin], handoff
    return [origin, ref], (handoff+"\nA second experiment. Independently check that each witness "
            "obeys the conditions. None alone does not prove impossibility.\n"+attempt+
            "\nObserved [n, result] pairs: "+io.compact(result["pairs"]))


def run(cell, order, infer, dispatch, exercise):
    require(order["kind"] == "argument", "pilot scope")
    initial = compose.run(cell, order, infer, dispatch, exercise)
    ws = session.Workspace(**initial["workspace"])
    graph = Lineage()
    root = graph.put("order", version(order), scope="this order")
    draft = graph.put("hypothesis", ws.current["digest"], [root], scope="unverified interpretation")
    refs, view = investigate(cell, order, ws, graph, root, infer, dispatch)
    if not refs:
        return initial
    graph.withdraw(draft, "withhold conjecture for fresh derivation")
    route(cell, ws, "derive from observations")
    brief = (session.brief(order)+view+
             "\nSolve anew. Give the actual constructions requested. Check any proposed maximum "
             "against both observations. For impossibility exhaust the small cases. For an unbounded "
             "range, look for a run of consecutive base cases covering every residue modulo a "
             "permitted increment. Exhibit each construction and explain the induction. Only use "
             "this method if valid. No references to code or experiments. Up to 200 words.")
    if len(brief) > 8400:
        return initial
    answer = infer("rederive", "L1", dict(format="text", text=brief), 680)
    if not compose.clean(answer, 6300):
        return initial
    body = content(answer,order)
    check = exercise(body)
    proposal = graph.put("candidate", version(body), [root,*refs], scope="re-derivation")
    graph.put("screen", check, [proposal], scope="local only")
    graph.check()
    if check["verdict"] == "Pass":
        cell.totals["repairs"] += 1
        ws.save(body, check)
        initial.update(current=body, changed=body!=initial["first"], diagnostic=check, terminal="submit")
    initial.update(trial_graph=graph.__dict__)
    return initial
