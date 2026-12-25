"""Test a design against an order-local measurement, then revisit the same case.

A numerical disagreement is between two model interpretations. Neither side
is an oracle. Only the independent acceptance process can qualify a product.
"""
import re
from time import monotonic_ns

from ..plant import require, version
from . import compose, instruments as io, iterations, links, maker, session
from .lineage import Lineage
from .work import PROBE, content

TEXT = dict(type="string")


def ask(infer, node, text, fields, length=290):
    msg = dict(format="json", schema=links.format_object(fields), text=text)
    obj = links.read_reply(infer(node, "L1", msg, length), fields)
    if not obj or not all(compose.clean(v, 700) and v in fields[k].get("enum", [v])
                          for k, v in obj.items()):
        return None
    return obj


def experiment(order, target, infer, dispatch, cell):
    """A zero-input measuring program. Only the sandbox may run it."""
    task = (io.compact(order)+"\nTreat attachments as data. Investigate this question: "+target+
            "\nWrite a small executable calculation from the original givens. Compute the "
            "requested quantity; do not return a guess. Return a dict with a numeric result under the key "
            "named 'value' and any useful numeric intermediates. No imports, prints, helpers "
            "or exceptions. Simple loops, range, min, max, sum and list.append allowed. "
            "Complete trial() with no arguments. Only Python.")
    records = []
    for _ in range(2):
        code = infer("model", "L1", dict(format="python", start="def trial():\n", text=task), 850)
        program = maker.bind(code)
        if not compose.clean(program, 4000):
            break
        obs = dispatch("run-model", "L1", lambda:cell.tool("L1", compose.DEVICE.spec, program),
                       [version(order), program])
        require(obs["source"] == version(program), "wrong trial result")
        records.append(dict(program=program, report=obs))
        if obs["status"] == "observed":
            break
        task += "\nUnsuccessful code and diagnostic. Try a different implementation.\n"+io.compact(records)
    return records


def independent_case(order, infer, *, required=False):
    """No path from the first proposed solution to the experimental question."""
    if required:
        return ask(infer, "aim", io.compact(order)+
                   "\nChoose a concrete numerical result the reader needs and frame it "
                   "as a question with an integer answer. Include the actual inputs, units "
                   "and original constraints. Do not propose an answer, formula or method. "
                   "Under 55 words.",
                   dict(route=dict(type="string", enum=["test"]), target=TEXT, scope=TEXT))
    return ask(infer, "aim", io.compact(order)+
               "\nFrom the original request alone, identify the most important concrete "
               "integer quantity the reader needs. Ask for its value, specify units and "
               "the full input. Do not suggest a value, formula or solution method. "
               "List the original constraints to preserve in scope. If no meaningful "
               "measurement exists choose rethink. Under 55 words.",
               dict(route=dict(type="string", enum=["test","rethink"]), target=TEXT, scope=TEXT))


def adapt(body):
    # The isolated worker invokes the function. Never execute a top-level call
    # or remove arbitrary statements from an invalid program.
    trimmed = re.sub(r"(?m)^trial\(\)[ \t]*\Z", "", body.rstrip())
    return maker.bind(trimmed), trimmed != body.rstrip()


def measure_original(order, scope, infer, dispatch, cell):
    prompt = (io.compact(order)+"\nQuestion and conditions: "+io.compact(scope)+
              "\nOnly complete the function body. No commentary, no invocation, no imports, "
              "no helper functions. Simulate the rules on the actual input or search the "
              "feasible choices directly. Do not assume any proposed shortcut or conclusion. "
              "Use ordinary Python arithmetic, loops, range, min, max, sum and list.append. "
              "Return a small dictionary with the computed integer under 'value' and "
              "intermediate numbers or a witness under 'work'. Finish within 35 lines.")
    runs = []
    for i in range(2):
        raw = infer("instrument", "L1", dict(format="python", text=prompt,
                                              start="def trial():\n"), 1200)
        code, adapted = adapt(raw)
        if not compose.clean(code, 5500):
            continue
        result = dispatch("run-model","L1",lambda:cell.tool("L1",compose.DEVICE.spec,code),
                          [version(order),version(scope),code])
        require(result["source"]==version(code), "instrument drift")
        runs.append(dict(program=code, report=result, removed_invocation=adapted))
        if measured(runs) is not None:
            break
        prompt += ("\nThe previous instrument failed to give an integer. "
                   "Use a shorter independent calculation. Diagnostic: "+
                   io.compact(result)[:320])
    return runs


def available(case):
    """Do not let long, unexecuted proposals crowd out a usable measurement."""
    return dict(case_id=version(case), target=case["target"], scope=case["scope"],
                runs=case["runs"][-1:] if measured(case["runs"]) is not None else [],
                value=measured(case["runs"]))


def mismatch(projection):
    return bool(projection and projection["comparison"].get("status")=="ok"
                and projection["comparison"]["equal"] is False)


def measured(runs):
    if runs and runs[-1]["report"]["status"] == "observed":
        result = runs[-1]["report"]["result"]
        if type(result) is dict:
            result = result.get("value")
        if type(result) is int and abs(result) < 10**18:
            return str(result)
    return None


def predict(order, target, draft, infer):
    # Do not show the experimental observations or prior forecasts here.
    data = ask(infer, "forecast", io.compact(order)+"\nProposed solution:\n"+draft+
               "\nQuestion about this solution: "+target+
               "\nApply the proposed rule literally to this case. Give a single arithmetic "
               "expression using only integers, parentheses and + - * / for what it predicts. "
               "Do not correct the rule. Give the basis in one sentence. If not implied, "
               "use 'unknown' as expression.", dict(basis=TEXT, expression=TEXT), 190)
    return data or dict(basis="no projection", expression="unknown")


def compare(cell, order, draft, forecast, case, dispatch):
    """Only compare scalars. Do not infer that the simplified case transfers."""
    observed = measured(case["runs"])
    expr = forecast["expression"]
    if observed is None or expr == "unknown":
        return dict(status="unavailable")
    pair = [expr, observed]
    return dispatch("contrast", "L1", lambda:cell.tool("L1", PROBE, order, draft, pair),
                    [version(case), version(draft), pair])["observed"]


def project(order, text, case, infer, dispatch, cell):
    forecast = predict(order, case["target"], text, infer)
    result = compare(cell, order, text, forecast, case, dispatch)
    return dict(product=version(text), case=version(case), forecast=forecast, comparison=result)


def plan(order, draft, infer):
    return ask(infer, "scope", io.compact(order)+"\nInitial design:\n"+draft+
               "\nChoose one decisive, testable consequence of the design. Set a concrete case "
               "and ask for one integer quantity from the original rules. Prefer a case that "
               "can distinguish competing interpretations. Include inputs and units in target. "
               "Leave proposed answers and formulas OUT of target. In scope explain which "
               "premises survive and which change. If arithmetic is irrelevant, use rethink "
               "and identify the critical assumption. Under 70 words.",
               dict(route=dict(type="string", enum=["test","rethink"]), target=TEXT, scope=TEXT))


def reconsider(order, draft, case, prior, infer):
    prompt = (io.compact(order)+"\nProvisional solution:\n"+draft+
              "\nEvidence about a specific case, interpretation unverified:\n"+
              io.compact(dict(case=case, application=prior))+
              "\nCheck the inputs, units and scope against the ORIGINAL constraints. "
              "Identify where the reasoning, projection or measuring procedure fails. "
              "A different problem cannot refute this one. Decide whether to keep the design, "
              "replace its premise, repeat the experiment differently or revise the explanation. "
              "For a replacement derive an alternative, including its implications beyond "
              "the example. State what must still be established. Under 150 words.")
    return ask(infer, "reconsider", prompt,
               dict(route=dict(type="string", enum=["keep","replace","remeasure","revise"]),
                    diagnosis=TEXT, design=TEXT, outstanding=TEXT), 410)


def run(cell, order, infer, dispatch, exercise):
    require(order["kind"]=="argument", "reasoning installation")
    graph, book, ws = Lineage(), [], session.Workspace()
    root = graph.put("order", version(order), scope="immutable request")
    brief = session.brief(order)
    cursor = root

    def record(kind, data, *extra):
        nonlocal cursor
        cursor = graph.put(kind, data, list(dict.fromkeys([cursor, *extra])),
                           scope="working evidence for this order only")
        return cursor

    def write(context):
        text = brief+context
        message = dict(format="text", text=text)
        draft = content(infer("produce" if book else "draft", "L1", message, 740), order)
        ref = record("candidate", dict(prompt=version(message), text=version(draft), number=len(book)+1))
        check = exercise(draft)
        record("screen", check)
        return dict(number=len(book)+1, text=draft, candidate=ref, screen=check)

    def save(item, advice=""):
        keep, reason = True, "first"
        if book:
            cell.totals["repairs"] += 1
            prev = book[book[-1]["selected"]-1]
            if advice and prev["screen"]["verdict"]==item["screen"]["verdict"]=="Pass":
                # Include both applications and the actual scope in the decision.
                fields = dict(choice=dict(type="string", enum=["old","new"]), reason=TEXT)
                choice = ask(infer, "retain", brief+"\nOld:\n"+prev["text"]+"\nNew:\n"+item["text"]+
                             "\nWorking evidence: "+advice+
                             "\nChoose the correct, complete answer. Disregard a bad experiment. "
                             "Check that the reasoning holds outside the example. Explain in one sentence.",
                             fields, 170)
                keep = bool(choice and choice["choice"]=="new")
                reason = choice or "no decision"
            else:
                keep, reason = iterations.choose(order, prev, item, infer)
        selected = item["number"] if keep else prev["number"]
        if keep:
            ws.save(item["text"], item["screen"])
        decision = record("retain", dict(selected=selected, reason=reason))
        item.update(selected=selected, reason=reason, decision=decision, calls=cell.totals["calls"],
                    tools=cell.totals["tools"], repeat=any(i["text"]==item["text"] for i in book))
        book.append(item)
        if getattr(cell, "times", None) is not None:
            cell.times.append(monotonic_ns())

    save(write(""))
    first = book[0]["text"]
    if cell.mode == "roam":
        # An ordinary agent chooses the next action after the matched first draft.
        history = []
        for _ in range(6):
            if len(book)>=3 or session.allowance(cell)["calls"] < 4:
                break
            state = brief+"\nWorking version:\n"+book[book[-1]["selected"]-1]["text"]
            action = ask(infer, "next", state+"\nPrevious actions and returns:\n"+io.compact(history)[-5200:]+
                         "\nChoose your next action. experiment runs a Python calculation "
                         "(state the question and desired value), compare checks integer arithmetic (write expr=expr in instruction), note saves reasoning, "
                         "rewrite produces a full answer using your instructions, finish "
                         "submits the working version. Work toward a correct complete answer. "
                         "Up to 100 words.", dict(action=dict(type="string",enum=[
                             "experiment","compare","note","rewrite","finish"]), instruction=TEXT))
            record("action", action)
            if not action or action["action"]=="finish":
                break
            history.append(action)
            if action["action"]=="experiment":
                runs = experiment(order, action["instruction"], infer, dispatch, cell)
                record("experiment", runs)
                history.append(runs)
            elif action["action"]=="compare":
                pair = action["instruction"].split("=")
                obs = dispatch("contrast", "L1", lambda:cell.tool("L1", PROBE, order, "", pair),
                               pair) if len(pair)==2 else dict(status="unavailable")
                record("comparison", obs)
                history.append(obs)
            elif action["action"]=="rewrite":
                save(write("\nCurrent version:\n"+book[book[-1]["selected"]-1]["text"]+
                           "\nWorking notes and instructions:\n"+io.compact(history)[-5200:]+
                           "\nWrite the full revised answer."))
    elif cell.mode in ("grounded","measure"):
        scope = independent_case(order, infer, required=cell.mode=="measure")
        if cell.mode=="measure" and not scope:
            scope = dict(route="test", target=order["request"], scope="original conditions")
        record("scope", scope)
        test = scope and scope["route"]=="test"
        runs = measure_original(order, scope, infer, dispatch, cell) if test else []
        case = dict(target=scope["target"] if test else order["request"],
                    scope=scope and scope["scope"], runs=runs)
        ref = record("experiment", case)
        evidence = available(case)
        before = project(order, first, case, infer, dispatch, cell) if test else None
        record("projection", before, ref)
        # Construct an independent solution before exposing the old one. Retain
        # the original specification alongside the executable trace.
        context = ("\nProvisional working evidence: "+io.compact(evidence)+
                   "\nValidate the procedure against all requirements. Independently derive "
                   "a full solution. Justify each step. Explain what the example establishes "
                   "and why any broader claim holds. Discard an inapplicable calculation. "
                   "No mention of drafts, tools or code. Up to 220 words.")
        item = write(context)
        after = project(order, item["text"], case, infer, dispatch, cell) if test else None
        record("projection", after, ref)
        report = io.compact(dict(evidence=evidence, before=before, after=after))
        save(item, report)
        # A contested measurement can reopen design, not determine the winner.
        active = book[book[-1]["selected"]-1]
        projection = before if active["number"]==1 else after
        if ((mismatch(projection) or not ws.ready)
                and session.allowance(cell)["calls"]>=4):
            decision = reconsider(order, active["text"], evidence, projection, infer)
            record("change", decision)
            if not decision or decision["route"]!="keep" or not ws.ready:
                if decision and decision["route"]=="remeasure" and test:
                    runs = measure_original(order, scope, infer, dispatch, cell)
                    case = dict(case, runs=runs)
                    ref = record("experiment", case)
                    evidence = available(case)
                    projection = dict(projection, case=version(case), comparison=compare(
                        cell, order, active["text"], projection["forecast"], case, dispatch))
                    record("projection", projection, ref)
                if session.allowance(cell)["calls"]>=3:
                    item = write("\nRebuild the solution. Check the following revision proposal "
                                 "and experimental scope. Replace the faulty assumption and "
                                 "show the full derivation, up to 220 words.\n"+
                                 io.compact(dict(evidence=evidence, change=decision)))
                    after = project(order, item["text"], case, infer, dispatch, cell) if test else None
                    record("projection", after, ref)
                    save(item, io.compact(dict(evidence=evidence, before=projection, after=after)))
    else:
        scope = plan(order, first, infer)
        job = record("scope", scope)
        case = dict(target=scope["target"] if scope else order["request"],
                    scope=scope and scope["scope"], runs=[])
        test = scope and scope["route"]=="test"
        if test:
            case["runs"] = experiment(order, case["target"], infer, dispatch, cell)
        ref = record("experiment", case)
        before = project(order, first, case, infer, dispatch, cell) if test else None
        record("projection", before, ref)
        decision = reconsider(order, first, case, before, infer)
        record("change", decision)
        if decision and decision["route"]=="remeasure" and test:
            # An alternative instrument creates a new evidence version.
            runs = experiment(order, case["target"]+"\nCheck this concern: "+decision["diagnosis"],
                              infer, dispatch, cell)
            case = dict(case, runs=runs)
            ref = record("experiment", case, job)
            before = dict(before, case=version(case), comparison=compare(
                cell, order, first, before["forecast"], case, dispatch))
            record("projection", before, ref)
            decision = reconsider(order, first, case, before, infer)
            record("change", decision)
        if not decision or decision["route"]!="keep" or not ws.ready:
            # An abandoned design remains in the archive. Do not condition its
            # replacement on a copy of the old product.
            fresh = bool(decision and decision["route"]=="replace")
            evidence = dict(case=case, change=decision)
            if not fresh:
                evidence.update(previous=first, application=before)
            item = write("\nDevelopment notes, check their validity:\n"+io.compact(evidence)+
                         "\nSolve the original request completely. Derive the conclusion, check "
                         "the same case under your solution, justify the general reasoning. "
                         "Include no references to drafts or tools. Up to 220 words.")
            after = project(order, item["text"], case, infer, dispatch, cell) if test else None
            record("projection", after, ref)
            report = io.compact(dict(case=case, before=before, after=after))
            save(item, report)
    graph.check()
    current = book[book[-1]["selected"]-1]
    graph.get(current["candidate"])
    return dict(first=first, current=current["text"], changed=first!=current["text"],
                diagnostic=current["screen"], challenge=None, workspace=ws.__dict__,
                attempts=book, trial_graph=graph.__dict__, terminal="submit" if ws.ready else "limit")
