"""Successful production record bindings. No sampling during replay."""
from ..plant import decode, read, require, version
from . import planning, plugins, portfolio, workflow
from .equipment import passes
from .llama import Local


def validate_trials(events, adaptive, choice):
    """Each accepted step has exactly one successful inference and test per trial."""
    authority = {
        "Selection": ("observation", "L1", "L1"),
        "FinalChoice": ("observation", "L1", "L1"),
        "work": ("control", "L2", "L1"),
        "Repair": ("control", "L1", "L1"),
        "Generated": ("data", "L0", "L1"),
        "Assessment": ("observation", "L1", "L1"),
        "Defect": ("observation", "L1", "L1"),
        "StageAccepted": ("observation", "L1", "L2"),
    }
    expected, actual = [], []
    for e in events:
        event, row = e["event"], e["details"]
        if event in authority:
            require((e["channel"], e["sender"], e["to"]) == authority[event], "trial authority")
            actual.append(event)
        elif event == "Inference" and row["node"] != "plan" and row["state"] == "ok":
            actual.append(event)
        elif event == "Tested" and row["node"] != "qa":
            actual.append(event)
        if event == "StageAccepted":
            limit = row["trial"]
            require(type(limit) is int and 1 <= limit <= 3, "invalid attempt count")
            expected.append("work")
            for i in range(limit):
                if i:
                    expected.append("Defect")
                    if choice.optimizer == "guide" and i == 2:
                        expected.append("Selection")
                    expected.append("Repair")
                expected.extend(["Inference", "Generated", "Tested"])
                if adaptive:
                    expected.append("Assessment")
            if plugins.contest(choice):
                if limit <= portfolio.batch(choice.optimizer):
                    expected.append("Selection")
                expected.append("FinalChoice")
            expected.append("StageAccepted")
    require(actual == expected, "trial sequence")


def validate_history(path, events, stats, specs, request, plan, policy, api=None):
    def items(event):
        return [x["details"] for x in events if x["event"] == event]

    auth = {"integrate": "g3", "accept": "gate", "authorize": "permit", "provide": "Delivered"}
    actors = dict(objective="L4", g1="L3", g2="L3", g3="L1", evidence="QA", gate="QA",
                  permit="Release", instance="L2", summary="L3", decision="L4")
    for key, actor in actors.items():
        data = decode(read(path/(key+".json")))
        records = [e for e in events if e["event"] == key]
        require(len(records) == 1 and records[0]["sender"] == actor and records[0]["to"] == "DB"
                and records[0]["details"] == {"sha256": version(data)}, "object event")
    require(decode(read(path/"decision.json")) == dict(summary=version(stats), next="Continue"),
            "decision binding")
    for i, event in enumerate(events):
        if event["event"] == "authorized":
            action = event["details"]["action"]
            after = auth.get(action, "StageAccepted")
            require(i+1 < len(events) and events[i+1]["event"] == after
                    and (after != "StageAccepted" or action == "accept-"+events[i+1]["details"]["node"]),
                    "out-of-order permission")
    require(items("intake") == [dict(attachment=stats["attachment"], request=version(request), arm="B")],
            "intake binding")
    require(len(items("PlanRejected")) == stats["rejected"] and stats["plan_ok"] is True
            and len(items("Recovery")) == stats["recoveries"] and len(items("Repair")) == stats["repairs"],
            "loop totals")

    stages = [n for n in plan["schedule"] if n in specs]
    boundary = ["g2", "dispatch"]
    for _ in stages:
        boundary.extend(["work", "StageAccepted"])
    if "parts" in plan:
        boundary.append("Composed")
    boundary.append("g3")
    require([e["event"] for e in events if e["event"] in boundary or e["event"] == "Composed"]
            == boundary, "dispatch sequence")
    choice = plugins.restore(plan["plugins"])
    require((events[0]["channel"], events[0]["sender"], events[0]["to"], events[0]["event"])
            == ("data", "L4", "L3", "PluginSet") and events[1]["event"] == "intake"
            and items("PluginSet") == [dict(record=plan["plugins"])], "plugin selection")
    require(choice == plugins.Selection() or (plan["quality_loop"] == "e5" and policy == "bound-v2"),
            "plugin compatibility")
    active = None
    dispatched = False
    adaptive = plan["quality_loop"] == "e5"
    racing = plugins.contest(choice)
    if racing or choice.harness in ("compact", "recast", "literal", "formula", "flow", "plain"):
        require(plan["route"] == "single" and api and len(stages) == 1, "candidate scope")
    validate_trials(events, adaptive, choice)
    local_id = "public-vector-v2" if adaptive else "public-check-v1"
    require(not adaptive or policy == "bound-v2", "repair contract")
    require(len(items("Assessment")) == (len(items("Generated")) if adaptive else 0), "observations")
    observation, decision = None, None
    trial = 0
    first, accepted, numbers = {}, {}, {}
    feedback, previous = None, None
    issue = ""
    repairs = reused = 0
    for e in events:
        data = e["details"]
        kind = e["event"]
        if kind == "dispatch":
            require((e["channel"], e["sender"], e["to"]) == ("control", "L3", "L2")
                    and data == dict(plan=version(plan)), "dispatch binding")
            dispatched = True
        if kind == "work":
            episode = workflow.Episode(choice)
            active = data["node"]
            require((e["channel"], e["sender"], e["to"]) == ("control", "L2", "L1")
                    and active == stages[len(accepted)], "work authority")
            contract = data
        if kind == "Composed":
            require((e["channel"], e["sender"], e["to"]) == ("observation", "L1", "L2")
                    and specs.keys() == accepted.keys(), "assembly authority")
        if kind == "PlanRejected":
            issue = data["reason"]
        if kind == "Inference":
            node = data["node"]
            if node == "plan":
                msg = planning.prompt(plan["route"], request, specs, api, issue)
                require(e["to"] == "L3" and not first and not accepted and not dispatched, "planner authority")
            else:
                require(active == node and node in specs and e["to"] == "L1" and node not in accepted, "agent authority")
                step = plan["steps"][node]
                require(set(step["deps"]) <= accepted.keys(), "premature inference")
                needed = set(step["deps"])
                for k in reversed(accepted):
                    if k in needed:
                        needed.update(specs[k]["uses"])
                parents = [k for k in accepted if k in needed]
                prefix = workflow.join(accepted[k] for k in parents) if parents else ""
                require(contract == dict(node=node, operation="generate",
                        inputs=version([[specs[node]], prefix]), limit=step["attempts"]),
                        "work binding")
                if choice.harness in ("compact", "literal", "formula", "flow", "plain"):
                    msg = episode.condense(request, specs[node], feedback)
                elif adaptive and feedback:
                    msg = episode.message(request, specs[node], prefix, feedback)
                else:
                    msg = workflow.context(request, [specs[node]], prefix, step["approach"], feedback, policy)
            if racing:
                require(node != "plan" and trial < 3, "trial number")
                msg = dict(msg, temperature=portfolio.TEMPERATURES[trial])
            require(data["message"] == msg, "wrong inference context")
            if data["state"] != "ok":
                continue
            reply = data["response"]
            require(reply["prompt"] == version(Local().prompt(msg)), "wrong prompt")
            if node != "plan":
                code, edit = workflow.candidate_text(msg, reply["text"], prefix, policy, feedback)
                numbers[node] = data["number"]
                first.setdefault(node, code)
                previous = None
        if kind == "Generated":
            trial += 1
            require(data["edit"] == edit and data["trial"] == trial and data["node"] == node and data["output"] == version(code)
                    and data["candidate"] == version(workflow.join([prefix, code])), "generation")
        if kind == "Tested" and data["node"] != "qa":
            functions = [specs[k] for k in parents] + [specs[node]]
            require(e["to"] == "L1" and data["node"] == node and data["device"] == local_id
                    and data["target"] == version(workflow.join([prefix, code]))
                    and data["cases"] == version(functions), "local test binding")
            previous = data["result"]
        if kind == "Assessment":
            require(adaptive and previous and e["sender"] == e["to"] == "L1", "unexpected assessment")
            refs = {k: version(accepted[k]) for k in parents}
            observation, decision = episode.observe(previous, functions, code, trial, step["attempts"], refs)
            require(data == dict(observation=observation, decision=decision), "assessment binding")
        if kind in {"Selection", "FinalChoice"}:
            values = [r[2] for r in episode.pool]
            winner = max(range(len(values)), key=values.__getitem__)
            require(racing and version(data) == version(episode.selection(winner, values)),
                    "unbound selected candidate")
        if kind == "Defect":
            require(data["node"] == node and data["trial"] == trial and previous is not None
                    and previous == data["result"] and previous["verdict"] == "Fail",
                    "defect binding")
        if kind == "Repair":
            require(previous is not None and previous["verdict"] == "Fail", "no defect")
            if adaptive:
                feedback = episode.repair(previous, code, prefix, specs[node])
                require(decision["action"] in {"revise", "contract", "preserve", "boundary", "format", "retain", "sample", "guide", "recast"}
                        and data == feedback["command"], "repair binding")
            else:
                feedback = dict(source=code, errors=previous["errors"][:4])
                require(data == dict(node=node, previous=version(code), defects=feedback["errors"],
                                     reuse=version(prefix)), "feedback binding")
            repairs += 1
            reused += len(parents)
        if kind == "StageAccepted":
            if racing:
                require(episode.selected == (code, previous, 1.0), "selection did not pass")
            require(passes(previous, functions) and data["target"] == version(code)
                    and data["node"] == node, "no valid local check")
            require(not adaptive or (decision and decision["action"] == "checked"
                    and decision["target"] == version(code)), "missing assessment")
            trial, observation, decision = 0, None, None
            accepted[node] = code
            active = None
            feedback, previous = None, None
    require(repairs == stats["repairs"] and reused == stats["reused"]
            and stats["first"] is (repairs == 0) and accepted.keys() == specs.keys()
            and read(path/"first.py") == workflow.assemble(plan, first).encode(), "first/repair binding")
    return accepted, numbers
