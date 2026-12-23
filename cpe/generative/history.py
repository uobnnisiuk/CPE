"""Successful production record bindings. No sampling during replay."""
from ..plant import decode, read, require, version
from . import planning, workflow, quality
from .equipment import passes
from .llama import Local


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

    adaptive = plan["quality_loop"] == "e5"
    local_id = "public-vector-v2" if adaptive else "public-check-v1"
    require(not adaptive or policy == "bound-v2", "repair contract")
    require(len(items("Assessment")) == (len(items("Generated")) if adaptive else 0), "observations")
    observation, decision = None, None
    trial = 0
    first, accepted = {}, {}
    feedback, previous = None, None
    issue = ""
    repairs = reused = 0
    for e in events:
        data = e["details"]
        kind = e["event"]
        if kind == "PlanRejected":
            issue = data["reason"]
        if kind == "Inference":
            node = data["node"]
            if node == "plan":
                msg = planning.prompt(plan["route"], request, specs, api, issue)
                require(e["to"] == "L3" and not first and not accepted, "planner authority")
            else:
                require(node in specs and e["to"] == "L1" and node not in accepted, "agent authority")
                step = plan["steps"][node]
                require(set(step["deps"]) <= accepted.keys(), "premature inference")
                needed = set(step["deps"])
                for k in reversed(accepted):
                    if k in needed:
                        needed.update(specs[k]["uses"])
                parents = [k for k in accepted if k in needed]
                prefix = workflow.join(accepted[k] for k in parents) if parents else ""
                if adaptive and feedback:
                    msg = workflow.repair_message(request, specs[node], prefix, observation, decision, feedback)
                else:
                    msg = workflow.context(request, [specs[node]], prefix, step["approach"], feedback, policy)
            require(data["message"] == msg, "wrong inference context")
            if data["state"] != "ok":
                continue
            reply = data["response"]
            require(reply["prompt"] == version(Local().prompt(msg)), "wrong prompt")
            if node != "plan":
                code = workflow.extract(msg.get("start", "")+reply["text"], prefix, policy)
                first.setdefault(node, code)
                previous = None
        if kind == "Generated":
            trial += 1
            require(data["trial"] == trial and data["node"] == node and data["output"] == version(code)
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
            observation, decision = workflow.assess(previous, functions, code, observation,
                                                    trial, step["attempts"], refs)
            require(data == dict(observation=observation, decision=decision), "assessment binding")
        if kind == "Defect":
            require(previous is not None and previous == data["result"] and previous["verdict"] == "Fail",
                    "defect binding")
        if kind == "Repair":
            require(previous is not None and previous["verdict"] == "Fail", "no defect")
            feedback = dict(source=code, errors=previous["errors"][:4])
            if adaptive:
                require(decision["action"] in {"revise", "contract", "preserve", "boundary", "format"}
                        and data == quality.command(observation, decision, code, prefix), "repair binding")
            else:
                require(data == dict(node=node, previous=version(code), defects=feedback["errors"],
                                     reuse=version(prefix)), "feedback binding")
            repairs += 1
            reused += len(parents)
        if kind == "StageAccepted":
            require(passes(previous, functions) and data["target"] == version(code)
                    and data["node"] == node, "no valid local check")
            require(not adaptive or (decision and decision["action"] == "checked"
                    and decision["target"] == version(code)), "missing assessment")
            trial, observation, decision = 0, None, None
            accepted[node] = code
            feedback, previous = None, None
    require(repairs == stats["repairs"] and reused == stats["reused"]
            and stats["first"] is (repairs == 0) and accepted.keys() == specs.keys()
            and read(path/"first.py") == workflow.assemble(plan, first).encode(), "first/repair binding")
