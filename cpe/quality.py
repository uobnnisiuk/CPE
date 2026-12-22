"""Independent final QA, persisted proof and release. No repair operations."""
from .plant import decode, digest, encode, read, require, save_new, version


def passed(result, count):
    return (type(result) is dict and result.keys() == {"verdict", "errors", "checked"}
            and result["verdict"] == "Pass" and result["errors"] == []
            and type(result["checked"]) is int and result["checked"] == count)


def accept(db, xri, guard, product, stats):
    order = decode(guard.pins.raw["order"])
    target = version(product)
    require(version(decode(read(db.path / "g3.json"))["product"]) == target, "unbound target")
    request = dict(order=order, product=product, gold=decode(guard.pins.raw["gold"]))
    review = xri.propose("QA", "defect rework" if stats["defects"] else "clean first pass")
    checks = []
    for _ in range(2 if review == "review" else 1):
        try:
            checks.append(xri.request("QA", "inspect", request))
        except TimeoutError:
            checks.append(dict(verdict="Inconclusive", errors=["equipment"], checked=0))
            break
    require(version(product) == target, "changed during inspection")
    ok = all(passed(result, len(order["tickets"])) for result in checks)
    db.send("observation", "QA", "L2", "Inspected", pass_all=ok, target=target)
    proof = dict(g1=db.objects["g1"], g3=db.objects["g3"], target=target,
                 method="inspector-v1", device=guard.pins.hashes["inspector"],
                 oracle=guard.pins.hashes["gold"], checks=checks)
    ref = db.put("QA", "evidence", proof)
    require(read(db.path / "evidence.json") == encode(proof), "proof missing")
    require(ok, "QA denied")
    gate = dict(target=target, evidence=ref)
    with guard.commit("QA", "accept"):
        db.put("QA", "gate", gate)
        db.send("control", "QA", "L2", "ProductAccepted", **gate)
    return gate


def release(db, guard, product, gate):
    target = version(product)
    with guard.commit("Release", "authorize"):
        require(db.objects.get("gate") == version(gate)
                and gate == dict(target=target, evidence=db.objects.get("evidence")),
                "wrong gate")
        evidence = decode(read(db.path / "evidence.json"))
        require(version(decode(read(db.path / "g3.json"))["product"]) == target, "wrong product")
        require(evidence["target"] == target and evidence["g3"] == db.objects["g3"]
                and evidence["g1"] == db.objects["g1"]
                and evidence["checks"] and all(passed(c, len(decode(guard.pins.raw["order"])["tickets"]))
                                               for c in evidence["checks"]), "invalid evidence")
        permit = db.put("Release", "permit", dict(gate=version(gate), target=target))
        db.send("governance", "Release", "Dispatch", "Permitted", permit=permit)
    data = encode(product)
    require(digest(data) == target, "wrong bytes")
    with guard.commit("Dispatch", "provide"):
        save_new(db.path / "delivery.json", data)
        db.send("data", "Dispatch", "Owner", "Delivered", target=target)
