"""Bounded L3 choice before G2. No access to supplementary answers or retries."""
from contextlib import ExitStack
from time import monotonic_ns

from .. import stock
from ..plant import HERE, Plant, audit, decode, digest, encode, read, require, save_new, version
from . import hypotheses, planning, plugins, relations, transfer
from .llama import Local

EDITS = (
    (HERE.parent/"records/e24/acquisition/edition.json",
     "18db3581e2fcc5dfb73725127f8671a503e51ac8e7293751dff378ee3a7c3a8e"),
    (HERE.parent/"records/e25/acquisition/edition.json",
     "2947f17e3b89487a57a6152bfbf3f0e65d0f7656b7e8508a9591d2f0f549f0ca"),
)
HEAD = EDITS[-1][1]


def decide(raw, approval, policy):
    require(policy in ("fixed", "adaptive") and stock.pin(approval), "unknown dispatch policy")
    order = decode(raw)
    planning.intake(order, order["request"])
    api = order["interface"]
    route, evidence = "whole", {}
    if policy == "adaptive":
        book = read(EDITS[-1][0])
        require(digest(book) == HEAD, "unapproved portfolio")
        match = transfer.match(api, decode(book), True)
        missing = [f for f in api["fields"] if f not in match["selected"]]
        result = hypotheses.search(api, missing, {}) if missing else None
        widths = {k: len(v) for k, v in result["options"].items()} if result else {}
        require(widths.keys() == set(missing), "incomplete capability probe")
        if all(widths.values()):
            route = "compose" if match["selected"] else "menu"
        evidence = dict(head=HEAD, fit=version(match), unique=list(match["selected"]),
                        residual=widths, search=version(result), comparisons=match["pairs"],
                        transitions=result["transitions"] if result else 0)
    return dict(contract="dispatch/1", policy=policy, order=digest(raw), assurance=approval,
                route=route, evidence=evidence)


def authorize(pins, selection, profile, seed):
    decision = decode(pins.raw["routing"])
    expected = decide(pins.raw["order"], pins.hashes["assurance"], decision["policy"])
    require(encode(expected) == pins.raw["routing"] and seed == 71
            and version(profile) == version(Local("q40").profile)
            and selection == plugins.Selection(harness=expected["route"])
            and pins.hashes.get("stock") == (HEAD if expected["route"] == "compose" else None)
            and decode(pins.raw["assurance"])["contract"] == "examples/1", "dispatch mismatch")
    relations.inspection(pins)


class OnDemand:
    """A fully reused graph never needs to boot the local model."""
    def __init__(self, stack, enabled):
        self.enabled = enabled
        self.stack = stack
        self.model = Local("q40")
        self.profile = self.model.profile
        self.live = False

    def count(self, message, timeout):
        require(self.enabled, "no model reservation")
        if not self.live:
            self.stack.enter_context(self.model)
            self.live = True
        return self.model.count(message, timeout)

    def generate(self, *args):
        require(self.live, "inference unavailable")
        return self.model.generate(*args)


def produce(root, raw, checks, approval, policy):
    from .runtime import submit
    begin = monotonic_ns()
    plant = Plant(root)
    plant.check()
    require(digest(checks) == approval, "unapproved tests")
    record = decode(checks)
    require(record.keys() == {"contract", "attachment", "policy"} and
            record["contract"] == "examples/1" and record["attachment"] == digest(raw), "wrong scope")
    relations.supplement(decode(raw), record["policy"])
    src, qa, proof = root/"input.json", root/"assurance.json", root/"route.json"
    save_new(src, raw)
    save_new(qa, checks)
    plan = decide(raw, approval, policy)
    save_new(proof, encode(plan))
    reuse = plan["route"] == "compose"
    if reuse:
        for path, pin in EDITS:
            stock.install(plant, path, pin)
    with ExitStack() as stack:
        model = OnDemand(stack, not reuse or bool(plan["evidence"]["residual"]))
        design_ns = monotonic_ns() - begin
        stats = submit(plant, "job", decode(raw)["request"], src, model, route="single",
                       selection=plugins.Selection(harness=plan["route"]),
                       expected_attachment=digest(raw), assurance=qa, expected_assurance=approval,
                       expected_stock=HEAD if reuse else None, spent_ns=design_ns,
                       routing=proof, expected_routing=version(plan))
    return dict(status=stats["status"], route=plan["route"], plan_ns=design_ns, starts=int(model.live))


def verify(root, raw, qa_pin, policy):
    from .runtime import Inputs
    from .verify import verify as replay
    src, qa, proof = root/"input.json", root/"assurance.json", root/"route.json"
    plan = decide(raw, qa_pin, policy)
    head = HEAD if plan["route"] == "compose" else None
    book = root/"stock.json" if head else None
    plant = Plant(root)
    path = plant.runs/"job"
    with plant.lock("boundary"):
        plant.check()
        stock.current(plant, head)
        pins = Inputs(src, qa, book, proof)
        require(pins.raw["order"] == raw and pins.hashes["assurance"] == qa_pin
                and pins.raw["routing"] == encode(plan)
                and (head or not (root/"stock.json").exists()), "dispatch drift")
        seal = audit(path)
        status = decode(read(path/"summary.json"))["status"]
        require(decode(read(path/"g1.json"))["inputs"] == pins.hashes, "input drift")
        if status == "Delivered":
            return replay(path, src, decode(raw)["request"], qa, book, proof)
        require(status in ("Blocked", "Exhausted") and not
                {"permit.json", "gate.json", "delivery.zip"} & seal.keys(), "bad refusal")
        stats = decode(read(path/"summary.json"))
        events = [decode(row) for row in read(path/"events.jsonl").splitlines()]
        stops = [e["details"] for e in events if e["event"] == "interlock" and e["sender"] == "GOV"]
        sets = [e["details"]["record"] for e in events if e["event"] == "PluginSet"]
        require(stops == [dict(reason=stats["reason"], status=status)]
                and not any(e["event"] == "Delivered" for e in events)
                and stats["arm"] == "B" and stats["attachment"] == digest(raw)
                and stats["profile"] == version(Local("q40").profile) and stats["seed"] == 71
                and sets == [plugins.manifest(plugins.Selection(harness=plan["route"]))]
                and decode(read(path/"decision.json")) == dict(summary=seal["summary.json"], next="Review"),
                "refusal drift")
        if stats["reason"] == "QA denied":
            from .equipment import passes
            evidence = decode(read(path/"evidence.json"))
            tests = relations.inspection(pins)
            require(evidence["g1"] == seal["g1.json"] and evidence["g3"] == seal["g3.json"]
                    and evidence["inspector"] == pins.hashes["generative/worker.py"]
                    and evidence["checks"] == version(tests) and not passes(evidence["result"], tests),
                    "missing QA refusal")
        pins.check()
        require(audit(path) == seal, "changed refusal")
        return dict(status=status)
