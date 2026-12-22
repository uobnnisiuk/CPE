"""One bounded experiment. IMP never writes the active recipe or the criteria."""

from .equipment import XRI, core_devices
from .resources import Bank
from .line import Recipe, run
from .plant import (Guard, Ledger, Pins, audit, decode, digest, read, require, safe_id)


def propose(xri, baseline):
    require(baseline["status"] == "Delivered", "no accepted sample")
    hint = xri.propose("IMP", "retry rework cost" if baseline["rework"] else "idle attempts capacity")
    require(hint == "trial", "defer experiment")
    return dict(attempts=1, rationale="bound retry cost", observed=baseline["rework"])


def limit(change):
    require(set(change) == {"attempts", "rationale", "observed"}
            and type(change["attempts"]) is int and change["attempts"] == 1,
            "immutable field or unknown change")
    return Recipe(attempts=1)


def compare(base, trial):
    """QA uses completed files, not a claimed improvement from the proposer."""
    a, b = audit(base), audit(trial)
    before, after = [decode(read(p / "summary.json")) for p in (base, trial)]
    same = a["g1.json"] == b["g1.json"]
    good = (same and before["status"] == after["status"] == "Delivered"
            and "delivery.json" in a and a["delivery.json"] == b.get("delivery.json")
            and "permit.json" in b and "gate.json" in b and "evidence.json" in b)
    return dict(baseline=before, candidate=after, comparable=same, equivalent=good,
                base_manifest=digest(read(base / "manifest.json")),
                trial_manifest=digest(read(trial / "manifest.json")))


def approve(change, review):
    limit(change)
    before, after = review["baseline"], review["candidate"]
    return (review["comparable"] and review["equivalent"]
            and after["calls"] < before["calls"] and after["intervention"] == 0
            and after["rework"] <= before["rework"])


def experiment(plant, name, source, order, gold):
    base = plant.lookup(source)
    with plant.lock("worker", False):
        audit(base)
        require(decode(read(base / "objective.json"))["trials"] >= 1, "L4 trial ceiling")
        require(decode(read(base / "g2.json"))["recipe"] == Recipe().config(), "baseline")
        pins = Pins(order, gold)
        require(decode(read(base / "g1.json"))["inputs"] == pins.hashes, "trial pins")
        db = Ledger(plant, name)
        guard = Guard(db, pins)
        xri = XRI(guard, Bank(core_devices(decode(pins.raw["model"]))))
        stats = decode(read(base / "summary.json"))
        change = propose(xri, stats)
        db.put("IMP", "proposal", dict(source=source, change=change))
        with guard.commit("GOV", "sandbox"):
            candidate = limit(change)
    trial_id = safe_id(name + "-shadow")
    run(plant, trial_id, order, gold, candidate)
    with plant.lock("worker", False):
        review = compare(base, plant.lookup(trial_id))
        sha = db.put("QA", "review", review)
        with guard.commit("GOV", "judge"):
            approved = approve(change, review)
            db.put("GOV", "approval", dict(review=sha, approved=approved))
        with guard.commit("L3", "stage"):
            effect = dict(action="CanaryEligible" if approved else "Reject",
                          active=Recipe().config(), trial=trial_id)
            db.put("L3", "effect", effect)
            db.send("observation", "L3", "L4", "experiment", **effect)
        db.seal()
        return effect
