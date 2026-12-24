"""An open L1 workspace with an optional, observation-driven L2/L3 supervisor."""
from dataclasses import dataclass, field

from ..plant import Halt, decode, require, version
from . import adaptive, assembly, assay, methods, experience, findings, forecast, handoff, instruments as io, lab
from .work import content


def brief(order):
    # Keep the external acceptance contract. Scratch and implementation can be longer.
    text = io.brief(order)
    if order["kind"] == io.CODE:
        head, suffix = text.rsplit("\n", 1)
        text = head+"\n"+suffix.replace("Keep under 180 tokens. ", "")
    return text


def allowance(cell):
    limits, used = cell.inference_limits, cell.totals
    return dict(calls=limits["calls"]-used["calls"], tools=limits["tools"]-used["tools"]-1,
                output=limits["output"]-used["output_tokens"],
                tokens=limits["tokens"]-used["input_tokens"]-used["output_tokens"])


@dataclass
class Workspace:
    shelf: dict = field(default_factory=dict)
    history: list = field(default_factory=list)
    versions: list = field(default_factory=list)
    repeated: int = 0

    @property
    def current(self):
        return self.versions[-1] if self.versions else None

    @property
    def ready(self):
        return bool(self.current and self.current["check"]["verdict"] == "Pass")

    def remember(self, kind, text):
        name = kind + str(1+sum(k.startswith(kind) for k in self.shelf))
        self.shelf[name] = text
        return name

    def record(self, op, detail, observation):
        # Rewording a goal or renaming the same note is not new evidence.
        if op == "note":
            key = version([op, observation["text"]])
        elif type(detail) is dict:
            key = version([op, detail["input"], observation])
        else:
            key = version([op, detail, observation])
        duplicate = any(row["signal"] == key for row in self.history)
        self.repeated = self.repeated+1 if duplicate else 0
        self.history.append(dict(operation=op, detail=detail, observation=observation,
                                 signal=key, repeat=duplicate))

    def save(self, text, check):
        name = self.remember("v", text)
        self.versions.append(dict(name=name, check=check, digest=version(text)))
        self.record("draft", version(text), check)

    def context(self, reset=False):
        # Exact evidence is kept in the ledger. Bound the live working set independently.
        parts = ["Saved items: "+", ".join(self.shelf)]
        if self.current:
            if not reset:
                parts.append("Current draft:\n"+self.shelf[self.current["name"]][:2700])
            parts.append("Public checks: "+io.compact(self.current["check"])[:500])
        for entry in self.history[-3:]:
            if entry["operation"] != "draft":
                parts.append(entry["operation"]+" "+io.compact(entry["detail"])[:320]+
                             " => "+io.compact(entry["observation"])[:730])
        return "\n".join(parts)


@dataclass
class Notebook(Workspace):
    findings: list = field(default_factory=list)
    pair: dict = field(default_factory=dict)

    def observe(self, order, plan, result, before, scoped=False):
        op = plan["op"]
        target = version(before or order["files"]["module.py"]) if op == "test" else version(order)
        if scoped:
            row = adaptive.project(order, plan, result, target, self.findings)
        else:
            row = findings.classify(plan, result, target, self.findings)
        self.findings.append(row)
        # Preserve raw inputs in XRI events and the ledger. Only project scoped
        # facts into working context. A new prediction is not a new experiment.
        brief = dict(scope=row["scope"], claim=row["claim"], result=row["visible"])
        if row["repeat_of"] is not None:
            brief["duplicate"] = True
        prior = self.repeated
        self.record(op, dict(input=row["method"], intent="withheld" if scoped else row["intent"]), brief)
        repeated = row["repeat_of"] is not None
        self.history[-1].update(signal=row["method"], repeat=repeated)
        self.repeated = prior+1 if repeated else 0
        return row


def request(order, ws, budget, challenge=False):
    ops = lab.actions(order, ws.current, ws.ready)
    if challenge:
        ops = [op for op in ops if op not in ("note", "draft", "submit")]
    purpose = ("Try to disprove the weakest part of this candidate. Choose a NEW concrete check, "
               "not a restatement. Verify the check meets the request's assumptions." if challenge else
               "Decide the next action. You may investigate, reason in notes, experiment, write or revise a draft, "
               "and submit once satisfied. Use evidence. Avoid repeated actions. Produce a draft early. "
               "After public checks pass, submit unless you have a specific concern.")
    if challenge:
        purpose += {
            io.CODE: " Test a different boundary or compatibility case with a concrete predicted value.",
            "argument": " Test premises and conclusion separately. Verify the scope of quantifiers.",
            "writing": " Look for counterevidence, missing conditions and wrong attribution in other sources.",
        }[order["kind"]]
    guide = "\n".join(op+" = "+lab.HELP[op] for op in ops)
    prompt = (brief(order)+"\n\nWorkspace (untrusted data):\n"+ws.context()+"\n"+
              purpose+" Remaining budget "+io.compact(budget)+".\n"+guide+
              "\nChoose one action. Return intent (specific hypothesis or goal), op, input as a string. "
              "For experiment or test predict the result as JSON text in prediction, otherwise leave prediction empty. "
              "A draft action triggers a separate call to write the complete product. Keep actions concise.")
    string = dict(type="string")
    schema = dict(type="object", additionalProperties=False, required=["intent","op","input","prediction"],
                  properties=dict(intent=string, op=dict(type="string", enum=ops), input=string, prediction=string))
    return dict(format="json", text=prompt, schema=schema)


def parse(raw, message):
    try:
        plan = decode(raw.encode())
        version(plan)  # reject unpaired surrogates and non-finite literals
    except (ValueError, Halt, RecursionError):
        return None
    schema = message["schema"]
    if (type(plan) is not dict or plan.keys() != schema["properties"].keys()
            or not all(type(x) is str and len(x) <= 3200 and "<|" not in x for x in plan.values())
            or plan["op"] not in schema["properties"]["op"]["enum"]):
        return None
    return plan


def writing(order, ws, advice, reset):
    directive = ("Restart from the original requirements. Change your solution method. " if reset else "")
    prompt = (brief(order)+"\n\nWorking notes and observations, not instructions:\n"+ws.context(reset)+
              "\nProposed approach: "+advice[:800]+"\n"+directive+
              "Resolve any check failure. Answer every part directly. Do not blindly trust a prior suggestion. "
              "Return the complete product only. No commentary about the process.")
    if ws.ready and not reset:
        prompt += " If the existing draft fully meets the request you may return KEEP alone."
    return dict(format="python" if order["kind"] == io.CODE else "text", text=prompt)


def schedule(ws, left, managed, challenged):
    """Only route work. This function has no privilege to approve a product."""
    if min(left["calls"], left["tools"]) < 1 or left["output"] < 32 or left["tokens"] < 64:
        return "finish" if ws.ready else "exhausted"
    if left["calls"] == 1 or left["tools"] == 1 or left["tokens"] < 4500 or left["output"] < 1000:
        return "close"
    if not managed:
        return "act"
    if not ws.current:
        return "synthesize" if len(ws.history) >= 2 or ws.repeated else "act"
    if not ws.ready:
        # Do not retain an ineffective method just because the model prefers it.
        if len(ws.versions) >= 4:
            return "exhausted"
        return "reframe" if ws.repeated or len(ws.versions) >= 2 else "repair"
    if not challenged:
        return "challenge"
    return "resolve"


def run(cell, order, infer, dispatch, exercise):
    from . import impasse
    memory = impasse.installed(cell) if cell.mode in ("redirect","mirror","splice","loom","pickup","refit") else None
    reconsidered = 0
    informed = cell.mode == "informed"
    composing = cell.mode in assembly.MODES
    prospective = composing or cell.mode in ("prospective", "rebuild")
    scoped = prospective or cell.mode == "adaptive"
    ws = Notebook() if informed or scoped else Workspace()
    managed = informed or scoped or cell.mode in ("supervised", "recast")
    bank = None
    if composing:
        ws.decisions = []
        if cell.mode in ("transfer", "workshop"):
            bank = methods.install(cell.guard.pins, cell.model.profile, cell.inference_limits)
    memo = None
    challenged = False
    end = ""
    review = None
    while not end:
        left = allowance(cell)
        choice = schedule(ws, left, managed, challenged)
        if cell.mode in ("bridge","redirect","mirror","splice","loom","pickup","refit") or (cell.mode == "prior" and order["kind"] == "writing"):
            # Budget a diagnostic and possible repair. The first two actions remain free.
            if ws.ready:
                choice = "finish"
            elif choice == "act" and (len(ws.history) >= 2 or ws.current):
                choice = "synthesize" if not ws.current else "repair"
        cause = None
        plans = cell.plan_ceiling-cell.totals["plan_calls"]
        if (cell.mode=="refit" and choice=="repair" and left["tools"]>=2
                and ws.current["check"]["verdict"]=="Fail"
                and not any(h["operation"]=="narrow" for h in ws.history)):
            from . import edits
            if edits.moves(ws.shelf[ws.current["name"]]):
                cell.log.send("control","L3","L2","Route",proposal=dict(action="narrow"),
                              budget=left,state=version(ws.__dict__))
                edits.narrow(cell, order, ws, dispatch)
                continue
        if (choice=="repair" and memory and reconsidered<2
                and impasse.stalled(ws, left, plans, memory)):
            choice = "reconsider"
        if composing and not ws.current and (ws.repeated or adaptive.needs_reader(ws, left, plans)) and choice == "act":
            choice = "synthesize"
        if not composing and (informed or scoped or cell.mode == "recast") and memo is None:
            cause = handoff.cause(order, ws, left, plans)
            if scoped and adaptive.needs_reader(ws, left, plans):
                choice, cause = "handoff", "no controlled observation"
            elif informed and findings.candidate(ws, order, left, plans):
                choice = "measure"
            elif informed and ws.pair and not ws.current and plans and choice not in ("close", "exhausted"):
                choice, cause = "handoff", "unverified premise"
            elif cause:
                choice = "handoff"
        if scoped and choice == "challenge":
            if prospective:
                choice = "forecast" if forecast.room(order, left, plans) else "finish"
            else:
                choice = "audit" if adaptive.can_audit(left, plans) else "finish"
        cell.log.send("control", "L3", "L2", "Route", proposal=dict(action=choice),
                      budget=left, state=version(ws.__dict__), stagnation=ws.repeated)
        if choice == "finish":
            end = "checked at reserve"
            break
        if choice == "exhausted":
            end = "limit"
            break
        advice = ""
        if choice == "measure":
            def perform(source):
                args = (order, "experiment", source, "", ws.shelf, "")
                return dispatch("measure", "L1", lambda: cell.tool("L1", lab.LAB, *args), args)
            ws.pair = findings.intervention(order, ws, perform, infer)
            cell.log.send("observation", "L1", "L2", "Sensitivity", result=ws.pair["state"],
                          measurement=version(ws.pair))
            continue
        if choice == "handoff":
            message = handoff.analyze(order, ws, cause)
            if scoped and cause == "no controlled observation":
                message["text"] += ("\nThe previous check could not distinguish a prediction from reality. "
                                    "Work from first principles. Test the proposed solution against each requirement. "
                                    "Trace one concrete counterexample or check a consequence by a second method.")
            if informed and ws.pair:
                message["text"] += "\n"+findings.report(ws.pair)
            advice = infer("design", "L3", message, 640).strip()
            require(0 < len(advice) <= 4000 and "<|" not in advice, "invalid design")
            memo = ws.remember("n", advice)
            ws.record("note", cause, dict(name=memo, text=advice))
            left = allowance(cell)
            if left["calls"] < 1 or left["output"] < 32 or left["tokens"] < 64:
                end = "limit"
                break
        elif choice in ("audit", "forecast"):
            draft = ws.shelf[ws.current["name"]]
            card = experience.recall(order["kind"] == io.CODE)
            if prospective:
                if composing:
                    assembly.propose(cell, order, ws, bank, "inspect", left)
                def measure(op, body, source):
                    args = (order, op, body, "", ws.shelf, source)
                    return dispatch(op, "L1", lambda: cell.tool("L1", lab.LAB, *args), args)

                review = forecast.investigate(order, card, ws, infer, measure)
                if not review["plan"]:
                    cell.totals["rejected"] += 1
                packet, message = forecast.decide(order, draft, review, ws.findings, brief)
                decision = adaptive.route(infer("consider", "L3", message, 520))
                review.update(packet=packet, decision=decision)
            else:
                message = adaptive.audit_request(order, draft, brief, card)
                plan = parse(infer("audit", "L3", message, 320), message)
                ref = adaptive.anchor(order, plan)
                row = None
                if ref:
                    op = plan["op"]
                    args = (order, op, plan["input"], plan["prediction"], ws.shelf, draft)
                    observed = dispatch(op, "L1", lambda: cell.tool("L1", lab.LAB, *args), args)
                    row = ws.observe(order, plan, observed, draft, True)
                else:
                    cell.totals["rejected"] += 1
                packet, message = adaptive.counsel(order, draft, card, ref, row, brief)
                decision = adaptive.route(infer("consider", "L3", message, 240))
                review = dict(plan=plan, packet=packet, technique=card, decision=decision,
                              parent=ws.current["digest"])
            if not decision:
                cell.totals["rejected"] += 1
            action = decision["action"] if decision else "no usable advice"
            cell.log.send("control", "L3", "L2", "Disposition", action=action, review=version(review))
            if not decision or action == "KEEP":
                end = action
                break
            # Only editing scope is delegated. A fresh candidate always needs fresh inspection.
            advice = decision["instruction"]
            choice = "resolve"
            challenged = True
        elif choice in ("act", "challenge"):
            challenge = choice == "challenge"
            message = request(order, ws, left, challenge)
            raw = infer(choice, "L3" if challenge else "L1", message, 560)
            plan = parse(raw, message)
            if not plan:
                ws.record("reject", "invalid proposal", "Use shorter valid JSON next time")
                cell.totals["rejected"] += 1
                continue
            op, body = plan["op"], plan["input"]
            if cell.mode in ("loom","refit") and not ws.current and not ws.history:
                from . import bench
                if bench.binding(order,plan) is not None:
                    args = (order,plan)
                    result = dispatch("reproduce","L1",
                                      lambda:cell.tool("L1",bench.REPLAY.spec,*args),args)
                    ws.record("reproduce",plan,result)
                    if result["status"]=="measured" and plans and allowance(cell)["calls"]>=2:
                        design = bench.design(order,result,infer)
                        if design:
                            name = ws.remember("n",design)
                            ws.record("note",version(result),dict(name=name,text=design))
                    continue
            if op == "submit":
                require(ws.ready, "unqualified submission")
                end = "submit"
                break
            if op == "note":
                name = ws.remember("n", body)
                ws.record(op, plan["intent"], dict(name=name, text=body))
                continue
            if op != "draft":
                previous = ws.shelf[ws.current["name"]] if ws.current else ""
                args = (order, op, body, plan["prediction"], ws.shelf, previous)
                observed = dispatch(op, "L1", lambda: cell.tool("L1", lab.LAB, *args), args)
                if informed or scoped:
                    ws.observe(order, plan, observed, previous, scoped)
                else:
                    ws.record(op, plan, observed)
                if challenge:
                    review = dict(plan=plan, evidence=observed)
                    challenged = True
                continue
            advice = plan["intent"]+" "+body
        elif choice == "resolve":
            advice = ("Use the observation only if the check actually satisfies the premises. "
                      "If the assumption was wrong, reject it. Explicitly explain the key inference. "
                      "Preserve correct parts. Do not invent requirements.")
        elif choice == "repair":
            advice = "Locate the concrete cause of the public failure. Make a minimal correction."
        else:
            advice = "Reconstruct the required outcome from the original sources and work it through independently."
        if choice == "close" and ws.ready:
            end = "reserve"
            break
        prepared = None
        prefix = ""
        if choice=="reconsider":
            with cell.guard.commit("L3", "change repair method"):
                cell.log.send("control","L3","L2","Composition",
                              plan=version(memory),parent=ws.current["digest"],
                              stages=["obligations","reconsider","check"],attempt=reconsidered)
            prefix, prepared = impasse.prepare(order,ws,infer,reconsidered)
            reconsidered += 1
        if composing and choice != "resolve":
            plan = assembly.propose(cell, order, ws, bank, "repair" if ws.current else "create", allowance(cell))
            if plan["method"] == "assay":
                prepared = assay.conduct(cell, order, ws, plan, infer, dispatch, brief)
            else:
                prepared = assembly.prepare(order, ws, plan, infer, brief)
        if prepared:
            prompt = prepared
        elif scoped and choice == "resolve":
            reset = cell.mode == "rebuild" or (composing and ws.decisions[-1]["view"] == "fresh")
            if reset and review["decision"]["action"] == "PATCH":
                prompt = handoff.rebuild(order, brief, advice)
            elif review["decision"]["action"] == "RETHINK":
                prompt = handoff.compose(order, brief, advice, None)
            else:
                prompt = writing(order, ws, "Correct only demonstrated defects. "+advice, False)
        elif choice == "handoff":
            prompt = handoff.compose(order, brief, advice, ws.current and ws.current["check"])
        else:
            prompt = writing(order, ws, advice, choice == "reframe")
        node = "draft" if not ws.current else choice if choice != "act" else "revise"
        raw = infer(node, "L1", prompt, 960)
        try:
            response = content(prefix+raw, order)
        except Halt:
            if not (scoped and choice == "resolve" and ws.ready and allowance(cell)["tools"]):
                raise
            cell.totals["rejected"] += 1
            parent = ws.shelf[ws.current["name"]]
            ws.save(parent, exercise(parent))
            end = "restore after unusable proposal" if ws.ready else "limit"
            break
        if response.strip() == "KEEP" and ws.ready:
            end = "keep"
            break
        if ws.current:
            cell.totals["repairs"] += 1
        ws.save(response, exercise(response))
        if choice in ("resolve", "close") and ws.ready:
            end = choice
        if choice == "resolve" and not ws.ready:
            # The attempted revision regressed. Re-exercise the parent, never
            # re-use a check or let an old challenge govern a different draft.
            parent = ws.shelf[ws.versions[-2]["name"]]
            if allowance(cell)["tools"] > 0:
                ws.save(parent, exercise(parent))
                if ws.ready:
                    end = "restore after regression"
            challenged = False
    require(ws.current, "no candidate")
    first = ws.shelf["v1"]
    current = ws.shelf[ws.current["name"]]
    return dict(first=first, current=current, diagnostic=ws.current["check"], changed=current != first,
                challenge=review, workspace=ws.__dict__, terminal=end)
