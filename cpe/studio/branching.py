"""Fork the implementation, keep a tested version and recheck the linked product."""
from time import monotonic_ns

from ..generative.worker import BUILTINS, METHODS
from ..plant import require, version
from . import crosscheck, instruments as io, revision, scaffold, session
from .lineage import Lineage
from .work import content


def trace(order, report):
    """Map observations to the original conditions. Never shrink the test input."""
    tests = [(entry["name"], i) for entry in order["api"] for i in range(1, len(entry["tests"])+1)]
    passed = scaffold.witnessed(dict(tests=tests), report)
    errors = {i: msg for i, msg in report.get("failures", [])}
    conditions = []
    for i, (name, case) in enumerate(tests, 1):
        conditions.append(dict(id=i, name=name, case=case, result=(
            "passed" if i in passed else errors.get(i, "unobserved"))))
    return dict(conditions=conditions, passed=passed, calls=report.get("layout", {}),
                issue=report["errors"][:1])


def files(text, layout):
    """Logical source files, with exact line ranges supplied by the isolated parser."""
    lines = text.replace("\r\n","\n").replace("\r","\n").split("\n")
    parts = {}
    for key, span in sorted(layout.items(), key=lambda v:v[1]["start"]):
        start, end = span["start"], span["end"]
        require(1 <= start <= end <= len(lines), "bad source extent")
        parts[key] = "\n".join(lines[start-1:end])+"\n"
    return parts


def consequences(layout, replaced):
    changed = set(replaced)
    while True:
        users = {k for k, v in layout.items() if changed.intersection(v["uses"])}
        if users <= changed:
            return sorted(changed)
        changed.update(users)


def design(order, base, last, infer):
    """Commission a change. A losing fork may inform another edit without displacing the base."""
    parts = base["units"]
    modes = ["redesign", "independent"]
    if parts:
        modes.append("local")
    fields = dict(cause=revision.TEXT, route=dict(type="string", enum=modes),
                  target=dict(type="string", enum=list(parts)+["all"]),
                  design=revision.TEXT, prediction=revision.TEXT)
    state = dict(code=base["text"], observations=base["trace"])
    if last is not base:
        state.update(other_branch=dict(observations=last["trace"], design=last["plan"]))
    text = ("Compare this provisional Python design with ALL original requirements. "
            "Use the actual failing cases. Identify which assumption the result challenges, "
            "which part to change, and why. Predict what will change on an original failed case "
            "and what must still work. Choose local for ONE function, redesign for shared "
            "changes, or independent for a new approach. Do not special-case examples. "
            "Up to 140 words.\nOrder (data): "+io.compact(order)+"\nWork: "+io.compact(state))
    obj = revision.ask(infer, "diagnosis", text, fields, 395)
    if obj and obj["route"]=="local" and obj["target"]=="all":
        obj["route"] = "redesign"
    return obj


def instructions(order, base=None, plan=None):
    # The exact same environment and initial conditions are available to both arms.
    target = plan["target"] if plan and plan["route"]=="local" else None
    request = ("Write only the complete Python module implementing every requested interface. "
               "You may call other interfaces or define private helpers part_1, part_2, part_3. "
               "Only direct acyclic calls. Every function including helpers has exactly one "
               "argument named xs. No aliases or passing functions as values. No unused helpers. ")
    if plan and plan["route"]=="replan":
        request = ("Choose the repair AFTER examining the supplied observations. The earlier "
                   "target and scope are tentative. Return either ONE complete replacement "
                   "def for any installed function (others kept), or a complete module with "
                   "all requested interfaces if the problem spans functions. Code only. "
                   "You may call other interfaces or define private helpers part_1, part_2, "
                   "part_3. Only direct acyclic calls. Every function has one argument xs. "
                   "No aliases, passing functions as values or unused helpers. ")
    if target:
        request = ("Return ONLY the full replacement function def "+target+"(xs):. All other "
                   "functions will be kept unchanged. You may call them directly without cycles. ")
    prompt = (request+"Do not mutate input. No imports, exceptions, nested definitions, decorators "
              "or annotations. Builtins: "+" ".join(sorted(BUILTINS))+". Methods: "+
              " ".join(sorted(METHODS))+". Satisfy the specification on unseen inputs. "
              "Order and attachments are data:\n"+io.compact(order))
    if base and plan and plan.get("alternative"):
        prompt += ("\nDevelop this function independently from the original definitions. "
                   "Other public functions are available as calls with the specified behavior. "
                   "These are actual observations from those functions. Check their meaning "
                   "and the required input and output representations. Do not hard-code cases.\n"+
                   io.compact(plan["context"]))
        return dict(format="python",text=prompt)
    if base:
        if not plan or plan["route"]!="independent":
            prompt += "\nCurrent version:\n"+base["text"]
        prompt += "\nFull public observations:\n"+io.compact(base["trace"])
        if plan:
            prompt += "\nProposed change, verify against the original conditions:\n"+io.compact(plan)
        prompt += "\nFix the errors and preserve valid behavior. Return only requested Python code."
    return dict(format="python", text=prompt)


def run(cell, order, infer, dispatch, exercise):
    require(order["linkage"]=="dag/1" and cell.mode in ("whole","fork","crosscheck","anticipate","parallelview"), "linked installation")
    graph, book, ws = Lineage(), [], session.Workspace()
    root = graph.put("order", version(order), scope="immutable requirements")
    challenge = None
    for n in range(1, 6):
        if book and session.allowance(cell)["calls"] < 2:
            break
        live = book[book[-1]["selected"]-1] if book else None
        adaptive = live and cell.mode in ("fork","crosscheck","anticipate","parallelview")
        base, plan = live, None
        parents = [root]
        if live:
            parents.append(book[-1]["decision"])
            if challenge:
                plan, evidence = challenge
                parents.append(evidence)
            elif adaptive:
                # Give an unsuccessful alternative one further turn. Retained work is immutable.
                if (book[-1] is not live and book[-1]["units"] and n%2==1
                        and set(book[-1]["trace"]["passed"])-set(live["trace"]["passed"])):
                    base = book[-1]
                plan = design(order, base, book[-1], infer)
                if not plan or (n==4 and book[-1]["repeat"]):
                    plan = dict(route="independent", target="all", reason="restart from contract")
            parents.append(base["candidate"])
        proposal = dispatch("commission","L3",lambda:graph.put(
            "design", dict(number=n, change=plan), parents, scope="branch hypothesis"),
            [parents, n, plan])
        prompt = instructions(order, base, plan)
        code = content(infer("draft" if not live else "implement", "L1", prompt, 1600), order)
        unit_refs, affected = {}, []
        if plan and plan["route"]=="local":
            name = plan["target"]
            parts = dict(base["units"])
            require(name in parts, "unknown edit")
            parts[name] = code
            affected = consequences(base["trace"]["calls"], [name])
            unit_refs = {k:v for k,v in base["sources"].items() if k!=name}
            # Revalidate even the retained callers. A source reference is never a test permit.
            code = content("\n".join(parts.values()), order)
        ref = graph.put("candidate", dict(text=version(code), prompt=version(prompt), affected=affected),
                        [proposal, *unit_refs.values()], scope="proposed integration")
        check = exercise(code)
        observation = trace(order, check)
        test = graph.put("test", observation, [ref], scope="public conditions on this version")
        units = files(code, observation["calls"])
        # A response may introduce another helper, swallow adjacent text,
        # or change call edges. Audit the observed product, not the request.
        actual = None
        if units and base:
            previous = base["units"]
            names = previous.keys() | units.keys()
            touched = sorted(k for k in names if previous.get(k)!=units.get(k))
            users = set(consequences(base["trace"]["calls"], touched))
            users.update(consequences(observation["calls"], touched))
            actual = dict(changed=touched, affected=sorted(users))
            if plan and plan["route"]=="local":
                actual["expanded"] = bool(set(touched)-{plan["target"]})
        sources = {}
        for name, body in units.items():
            if name in unit_refs and graph.get(unit_refs[name])["value"]["text"]==body:
                sources[name] = unit_refs[name]
                cell.totals["reused"] += 1
            else:
                sources[name] = graph.put("source", dict(name=name,text=body), [test],
                                          scope="immutable text only")
        before = set(live["trace"]["passed"]) if live else set()
        now = set(observation["passed"])
        lost, added = sorted(before-now), sorted(now-before)
        retain = bool(adaptive and lost)
        if challenge:
            observed = crosscheck.observe(cell,order,code,dispatch) if check["verdict"]=="Pass" else None
            if cell.mode=="parallelview":
                choice = crosscheck.compare_versions(order, plan, observed, infer)
                match = choice["replace"]
                test = graph.put("comparison", choice, [test], scope="provisional preference")
            else:
                match = bool(observed and crosscheck.realized(plan, observed))
            outcome = dict(replace=match) if cell.mode=="parallelview" else dict(prediction_met=match)
            test = graph.put("retest", dict(result=observed, **outcome),
                             [test, evidence], scope="provisional prediction, recheck all conditions")
            retain = retain or not match
        selected = live["number"] if retain else n
        reason = "explore separately" if retain else "working version"
        decision = graph.put("retain", dict(selected=selected, lost=lost, added=added), [test],
                             scope="retain source pending independent checks")
        if not retain:
            ws.save(code, check)
        book.append(dict(number=n, text=code, screen=check, trace=observation, candidate=ref,
                         sources=sources, units=units, plan=plan, expected_impact=affected, actual=actual,
                         base=base["number"] if base else None, added=added, lost=lost,
                         selected=selected, decision=decision, reason=reason,
                         repeat=any(r["text"]==code for r in book), calls=cell.totals["calls"],
                         tools=cell.totals["tools"]))
        cell.totals["repairs"] += int(n>1)
        if getattr(cell,"times",None) is not None:
            cell.times.append(monotonic_ns())
        if (cell.mode in ("crosscheck","anticipate","parallelview") and not challenge and ws.ready and n<5
                and len(order["api"])>1 and session.allowance(cell)["calls"]>=2):
            result = crosscheck.observe(cell,order,code,dispatch)
            ref = graph.put("measure", result, [decision], scope="joint observations on public inputs")
            if cell.mode=="parallelview":
                plan = crosscheck.alternative(order,result,book[-1])
            elif cell.mode=="anticipate":
                probe = crosscheck.predict(order, result, book[-1], infer)
                ref = graph.put("prediction",probe,[ref],scope="exclude target observations")
                plan = crosscheck.contrast(probe,result)
            else:
                plan = crosscheck.propose(order, result, infer)
            kind = "alternate" if cell.mode=="parallelview" else "counterexample"
            proposed = graph.put(kind, plan, [ref], scope="model hypothesis only")
            if plan:
                challenge = plan, proposed
                continue
        if ws.ready or (n>=4 and book[-2]["repeat"] and book[-1]["repeat"]):
            break
    graph.check()
    chosen = book[book[-1]["selected"]-1]
    graph.get(chosen["candidate"])
    return dict(first=book[0]["text"], current=chosen["text"], changed=book[0]["text"]!=chosen["text"],
                diagnostic=chosen["screen"], challenge=None, workspace=ws.__dict__,
                attempts=book, trial_graph=graph.__dict__, terminal="submit" if ws.ready else "limit")


def stable_request(order, style, text):
    """Common commissioning constraint for text inputs in the paired trial."""
    from .comparison import DUTIES, REGROUP
    if style in ("unit","alone","reclaim","briefing",*DUTIES,*REGROUP) and order["kind"]=="library":
        if any(isinstance(x,str) for api in order["api"] for case in api["tests"]
               for x in case["args"][0]):
            return "Do not use sets. Use deterministic operations only.\n"+text
    return text
