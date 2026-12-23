"""Read-only validation of successful runs, including rejected attempts."""
from ..equipment import NEEDS, validate_proposal
from ..plant import decode, digest, read, require, version


def check_trace(path, bank=None):
    def get(name):
        return decode(read(path / (name + ".json")))

    events = iter(decode(row) for row in read(path / "events.jsonl").splitlines())
    seq = calls = repairs = recoveries = 0

    def take(channel, actor, to, name, **fields):
        nonlocal seq
        seq += 1
        e = next(events, None)
        require(e and (e["seq"], e["run"], e["channel"], e["sender"], e["to"], e["event"])
                == (seq, path.name, channel, actor, to, name)
                and all(k in e["details"] and version(e["details"][k]) == version(val)
                        for k, val in fields.items()), "trace at " + str(seq))
        return e["details"]

    def put(actor, kind):
        data = get(kind)
        take("data", actor, "DB", kind, sha256=version(data))
        return data

    def auth(actor, action):
        take("governance", "GOV", actor, "authorized", action=action)

    g1, g2, g3 = get("g1"), get("g2"), get("g3")
    inventory = {d["id"]: d for d in g2["equipment"]}

    def equipment(actor, op, **fields):
        nonlocal calls
        calls += 1
        take("resource", actor, "XRI", op, call=calls)
        d = take("observation", "XRI", actor, op, call=calls, **fields)
        device = inventory.get(d["device"])
        require(device and device["operation"] == op and actor in device["roles"]
                and device["available"] and device["cost"] == 1, "invalid device")
        return d

    def proposal(actor, text, label):
        d = equipment(actor, "infer", input=version([actor, text]), state="ok")
        validate_proposal(actor, d["proposal"])
        if bank is not None:
            require(d["device"] in bank.eligible(NEEDS["infer"], actor, obj["calls"])
                    and version(bank.items[d["device"]].run(actor, text)) == d["output"],
                    "model replay")
        require(d["proposal"]["label"] == label and d["output"] == version(d["proposal"])
                and inventory[d["device"]]["quality"] == NEEDS["infer"].quality, "proposal")

    intake = take("data", "Owner", "L3", "intake", request=version(g1["request"]),
                  attachment=g1["inputs"]["attachment"])
    require(intake["policy"] in ("auto", "自動", "自動（CPEに一任）"), "policy")
    obj = put("L4", "objective")
    proposal("L4", "start within budget", "fund")
    take("control", "L4", "L3", "Start", **obj)
    put("L3", "g1")
    proposal("L3", "small batch single worker", g2["proposal"])
    put("L3", "g2")
    take("control", "L3", "L2", "dispatch", plan=version(g2), workers=1)
    steps, lineage = g2["steps"], g3["lineage"]
    require(lineage.keys() == steps.keys()-{"qa"} and g1["parent"] == version(obj)
            and g2["g1"] == version(g1) and g3["g2"] == version(g2), "graph links")
    done, live = {}, {}
    for _ in lineage:
        work = take("control", "L2", "L1", "work")
        node = work["node"]
        require(node in lineage and node not in done, "unknown or duplicate work")
        row, step = lineage[node], steps[node]
        op = step["device"]
        require(set(step["observe"]) <= live.keys()
                and work["observed"] == row["observed"] == {k: live[k] for k in step["observe"]},
                "inspection context")
        require(set(step["deps"]) <= live.keys() and row["operation"] == work["allowed"] == op
                and work["parents"] == row["parents"] == {k: done[k] for k in step["deps"]}
                and work["input"] == row["input"] and work["limit"] == step["attempts"], "work")
        tried, feedback = set(), None
        for attempt in range(1, step["attempts"]+1):
            agent = take("control", "L1", "L1", "Agent", node=node, attempt=attempt,
                         input=row["input"], feedback=feedback)
            device = agent["device"]
            require(device not in tried, "retry without change")
            tried.add(device)
            d = equipment("L1", op, node=node, input=row["input"], device=device)
            if d["state"] == "ok":
                take("data", "L0", "L1", "Generated", node=node, target=d["output"])
            if calls == row["call"]:
                require(d["state"] == "ok" and d["output"] == row["output"]
                        and device == row["device"], "accepted call")
                auth("L1", "accept-" + node)
                take("observation", "L1", "L2", "StageAccepted", node=node,
                     target=row["output"], call=calls, device=device)
                done[node] = row["output"]
                break
            require(d["state"] in ("ok", "error"), "unknown response")
            repair = d["state"] == "ok"
            loop = "Repair" if repair else "Recovery"
            repairs += int(repair)
            recoveries += int(not repair)
            rejected = take("observation", "L1", "L2", "Rejected", node=node, call=calls,
                            device=device, loop=loop)
            feedback = rejected["cause"]
            require(repair or feedback == "timeout", "recovery reason")
            take("control", "L1", "L1", loop, node=node, exclude=device,
                 attempt=attempt, cause=feedback)
        require(node in done, "unaccepted work")
        # Independently derive the last reader from the unexecuted suffix.
        live[node] = done[node]
        needed = {p for n, s in steps.items() if n not in done
                  for p in s["deps"] + s.get("observe", [])}
        released = {p: live.pop(p) for p in live.keys()-needed}
        if released:
            take("observation", "L2", "DB", "last-use", node=node, released=released)
    require(live.keys() == set(g1["contract"]["products"]), "unexpected live products")
    auth("L1", "integrate")
    put("L1", "g3")
    target = version(g3["artifacts"])
    package = digest(read(path / "delivery.zip"))
    take("observation", "L2", "L3", "Produced", target=target)
    take("control", "L2", "QA", "inspect", target=target)
    proof = get("evidence")
    for op, key in (("verify", "result"), ("properties", "properties")):
        response = equipment("QA", op, node="qa", state="ok", output=version(proof[key]))
        require(response["input"] == proof["equipment_input"], "QA input")
    take("observation", "QA", "L2", "Inspected", target=target, pass_all=True)
    put("QA", "evidence")
    auth("QA", "accept")
    gate = put("QA", "gate")
    require(gate == dict(evidence=version(proof), target=target, package=package), "gate")
    take("control", "QA", "L2", "ProductAccepted", **gate)
    auth("Release", "authorize")
    permit = put("Release", "permit")
    require(permit == dict(gate=version(gate), package=package), "permit")
    take("governance", "Release", "Dispatch", "Permitted", permit=version(permit))
    auth("Dispatch", "provide")
    take("data", "Dispatch", "Owner", "Delivered", package=package)
    instance = put("L2", "instance")
    require(instance == dict(id=path.name, g2=version(g2), nodes=dict.fromkeys(steps, "Accepted")),
            "instance")
    stats = put("L3", "summary")
    require(stats["calls"] == calls <= obj["calls"] and stats["inferences"] == 2
            and stats["attempts"] == len(done) + repairs + recoveries
            and stats["defects"] == stats["rework"] == repairs and stats["recoveries"] == recoveries
            and stats["first_pass"] is (repairs+recoveries == 0)
            and stats["status"] == "Delivered" and stats["phase"] == "complete", "performance")
    take("observation", "L3", "L4", "performance", summary=version(stats), **stats)
    take("observation", "L3", "IMP", "outcome", summary=version(stats),
         phase="complete", status="Delivered")
    decision = put("L4", "decision")
    action = "Review" if recoveries > 1 else "Continue"
    require(decision == dict(summary=version(stats), next=action, value=1), "decision")
    take("control", "L4", "Owner", action)
    require(next(events, None) is None, "trailing events")
