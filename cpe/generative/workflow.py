"""Agent work, defect-directed rework, and graph scheduling."""
from dataclasses import asdict
import json

from ..orders.harness import Work
from ..plant import Halt, require, version
from .equipment import LIMITS, passes
from . import aider_edit, plugins, portfolio, quality, rollouts, software

RULES = ("Return Python 3 code only. Your code block requests a run of the public test tool. "
         "Implement exactly the listed functions with their exact argument names. No imports, "
         "annotations, file access, printing, global code, tests or extra functions. "
         "Use plain builtins. Do not mutate inputs. Each 'uses' lists mandatory direct calls. Generalize beyond examples.")


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def context(request, targets, parents, approach, feedback, policy="prefix-v1"):
    prompt = RULES + "\nGoal: " + request + "\nImplement: " + compact(targets)
    if parents:
        prompt += "\nAlready implemented. Call these, do not repeat them:\n" + parents
    if approach:
        prompt += "\nPlanning suggestion (check against specification): " + approach
    if feedback:
        prompt += "\nPrevious attempt:\n" + feedback["source"]
        prompt += "\nPublic test feedback: " + compact(feedback["errors"])
        if any("direct dependencies" in e for e in feedback["errors"]):
            prompt += "\nCall every required helper explicitly, with parentheses in a loop. Do not pass the helper as a callback or redefine it."
        prompt += "\nCorrect the defect. Return the complete replacement for the requested functions."
    signatures = ["def " + f["name"] + "(" + ", ".join(f["args"]) + "):" for f in targets]
    prompt += "\nWrite these function definitions. Start with the first def line.\n" + "\n".join(signatures)
    message = dict(format="python", text=prompt)
    if policy == "bound-v2":
        require(len(targets) == 1, "one bound interface")
        message["start"] = signatures[0] + "\n"
    return message


def join(parts):
    return "\n\n".join(p.strip() for p in parts if p.strip()).strip()+"\n"


def extract(raw, prefix, policy="bound-v2"):
    # Remove only a byte-identical echo of the locked parent, never edit a body.
    code = raw.strip()+"\n"
    if prefix and code.startswith(prefix+"\n"):
        code = code[len(prefix):].lstrip("\n")
    elif prefix and policy == "bound-v2" and code.endswith("\n\n"+prefix):
        code = code[:-len(prefix)].rstrip("\n")+"\n"
    return code


def assess(result, validation, code, prior, trial, limit, parents):
    observation = software.observe(result, validation, code)
    decision = quality.decide(observation, prior, trial, limit, parents, retain={"boundary"})
    return observation, decision


def repair_message(request, spec, prefix, observation, decision, feedback):
    if decision["action"] == "revise":
        return context(request, [spec], prefix, "", feedback, "bound-v2")
    return software.revision(request, spec, prefix, observation, decision["action"], RULES)


class Episode:
    """State local to one authorized work contract."""
    def __init__(self, choice):
        self.choice = choice
        self.pool = []
        self.selected = None
        self.observation = self.decision = self.best = None

    def observe(self, result, functions, code, trial, limit, refs):
        seen, decision = assess(result, functions, code, self.observation, trial, limit, refs)
        if plugins.contest(self.choice):
            require(not refs and len(functions) == 1 and trial == len(self.pool)+1 <= limit == 3,
                    "candidate scope")
            score = portfolio.score(result, functions[0])
            self.pool.append((code, result, score))
            decision.update(reward=score, identical=any(row[0] == code for row in self.pool[:-1]))
            if not passes(result, functions) and trial < limit:
                decision["action"] = "guide" if trial == portfolio.batch(self.choice.optimizer) else "sample"
        if self.choice.harness == "recast" and decision["action"] == "revise":
            require(trial == 1 and len(functions) == 1 and not refs, "recast scope")
            decision["action"] = "recast"
        if self.choice.optimizer == "field":
            expected = [t["expected"] for t in functions[-1]["tests"]]
            uniform = len(functions) == 1 and all(
                type(x) is dict and x.keys() == expected[0].keys() for x in expected)
            cells = result.get("cells", []) if uniform else []
            require(type(cells) is list, "invalid field observations")
            unique = set()
            for cell in cells:
                i, key = cell["case"], cell["key"]
                require(type(i) is int and 1 <= i <= result["checked"] and key in expected[i-1]
                        and type(cell["pass"]) is bool and type(cell["actual"]) is str
                        and (i, key) not in unique, "invalid field observation")
                unique.add((i, key))
            score = sum(c["pass"] for c in cells)
            if score and not any(f["kind"] == "mutation" for f in seen["failures"]):
                if not self.best or score > self.best["score"]:
                    self.best = dict(source=code, score=score, cells=cells, trial=trial,
                                     errors=result["errors"][:2])
            if self.best:
                best = self.best
                decision["incumbent"] = dict(trial=best["trial"], target=version(best["source"]),
                                             score=best["score"], diagnostics=version(best["cells"]))
                if trial < limit and decision["action"] not in {"checked", "refer-parent"}:
                    # One change of basis is allowed after regression. Never repeat a stalled best.
                    if decision["action"] != "stalled" or score < best["score"]:
                        decision["action"] = "retain"
        self.observation, self.decision = seen, decision
        return seen, decision

    def selection(self, winner, rewards):
        require(rewards == [row[2] for row in self.pool], "reward drift")
        record = portfolio.selection(winner, rewards, [row[0] for row in self.pool])
        self.selected = self.pool[winner]
        return record

    def repair(self, result, code, prefix, spec):
        command = quality.command(self.observation, self.decision, code, prefix)
        if self.choice.harness in ("plain", "example", "clean"):
            from .software import differences
            return dict(command=command, source=code, changes=differences(result, spec))
        if command["strategy"] == "guide":
            require(self.selected is not None, "missing selected version")
            basis, test, _ = self.selected
            command.update(basis=version(basis), diagnostic=version(test))
            return dict(source=basis, result=test, command=command)
        if command["strategy"] != "retain":
            return dict(source=code, errors=result["errors"][:4], command=command)
        best = self.best
        command["basis"] = version(best["source"])
        errors = []
        for cell in best["cells"]:
            if not cell["pass"]:
                i, key = cell["case"], cell["key"]
                expected = spec["tests"][i-1]["expected"][key]
                errors.append(dict(example=i, field=key, expected=expected, actual=cell["actual"]))
        stable = [key for key in spec["tests"][0]["expected"]
                  if sum(c["key"] == key and c["pass"] for c in best["cells"]) == len(spec["tests"])]
        return dict(source=best["source"], errors=errors[:6] or best["errors"],
                    stable=stable, command=command)

    def condense(self, request, spec, feedback):
        """A single public API. The locked prefix already supplies the signature."""
        require(not spec["uses"], "dependency would be omitted")
        lines = [request, spec["spec"], "Examples (arguments -> result)"]
        for case in spec["tests"]:
            lines.append(compact(case["args"]) + " -> " + compact(case["expected"]))
        if self.choice.harness in ("plain", "example", "clean"):
            start = "def " + spec["name"] + "(" + ", ".join(spec["args"]) + "):\n"
            lines.extend([
                "Use concise Python. Build the population first with a comprehension.",
                "Count each unit once. Respect duplicates and ties exactly as specified.",
                "Find extreme values first, then filter the full list to aggregate ties.",
                "For a minimum, compare all feasible choices. Handle empty inputs.",
            ])
            if self.choice.harness == "example":
                lines[:0] = [
                    "Use short Python list comprehensions. Example of the desired style:",
                    "def word_lengths(words):",
                    "    sizes = [len(w) for w in words]",
                    "    short = sum(1 for n in sizes if n < 4)",
                    "    return {'letters': sum(sizes), 'short': short, 'largest': max(sizes, default=0)}",
                    "Now solve the following DIFFERENT task. Use your own intermediate values.",
                ]
            if feedback:
                require(self.observation["contract"] == version(spec), "feedback scope")
                if self.choice.harness == "example":
                    lines.append("Start again with a different expression for the failing values.")
                elif self.decision["action"] == "revise":
                    lines.extend(["Incorrect code:", feedback["source"]])
                lines.extend(["Public failures (example numbers start at 1):",
                              compact(feedback["changes"]), "Change the faulty calculation."])
            lines.append("Python body only. Use builtins. No imports, comments, helpers, "
                         "raise, mutation of inputs or tests. Return the exact dictionary.")
            return dict(format="python", text="\n".join(lines), start=start, constraint="plain-v1")
        if self.choice.harness in ("literal", "formula"):
            lines.extend([
                "Use the simplest direct definition, not an optimized algorithm.",
                "For a small discrete domain, enumerate every position with range and "
                "compute a list of values, one per position. Use simple comprehensions.",
                "Derive each output separately from the list. Include empty cases.",
            ])
        if feedback:
            observation = self.observation
            require(observation["contract"] == version(spec), "feedback scope")
            if self.decision["action"] == "revise":
                lines.extend(["Fix this incorrect version:", feedback["source"]])
            # Every reference answer is still present above. Avoid duplicating the input.
            for defect in observation["failures"][:4]:
                detail = defect.get("diagnostic", defect.get("actual", ""))
                lines.append(defect["id"] + " " + defect["kind"] + " " + detail[-160:])
            lines.append("Reconsider the failed logic and cover all edge cases.")
        start = "def " + spec["name"] + "(" + ", ".join(spec["args"]) + "):\n"
        if self.choice.harness == "formula":
            from .formula import message
            return message("\n".join(lines) + "\n", start.strip(), spec)
        lines.append("Complete the Python body. General solution, concise code only. "
                     "Builtins only. No imports, comments, helpers, raise, input mutation or tests.")
        return dict(format="python", text="\n".join(lines), start=start)

    def message(self, request, spec, prefix, feedback):
        action = self.decision["action"]
        if action == "recast":
            require(not prefix and self.choice.harness == "recast", "recast contract")
            return self.condense(request, spec, None)
        if action in ("sample", "guide"):
            base = context(request, [spec], "", "", None, "bound-v2")
            if action == "sample":
                return base
            return portfolio.revision(base, spec, feedback["source"], feedback["result"])
        if self.choice.harness == "aider" and action in {"revise", "boundary", "retain"}:
            return aider_edit.prompt(request, spec, feedback["source"], prefix, feedback["errors"])
        if action == "retain":
            msg = context(request, [spec], prefix, "", feedback, "bound-v2")
            msg["text"] += ("\nRepair the field calculations. Example numbers start at 1. "
                            "Preserve correct behavior for these fields: "+compact(feedback["stable"])
                            +". Recheck the specification, not just the examples. "
                            "Replace faulty logic even if it needs a new data structure. "
                            "Return the entire function body.")
            return msg
        return repair_message(request, spec, prefix, self.observation, self.decision, feedback)


def candidate_text(msg, response, prefix, policy, feedback, *, harness="whole"):
    if "binding" in msg:
        from .formula import render
        require(not prefix and policy == "bound-v2", "expression scope")
        return render(msg, response), "none"
    if msg.get("start") == aider_edit.SEARCH:
        change = aider_edit.apply(feedback["source"], response)
        return change, "applied" if change else "rejected"
    code = extract(msg.get("start", "") + response, prefix, policy)
    if harness == "clean":
        require(not prefix and policy == "bound-v2" and msg["constraint"] == "plain-v1",
                "normalization outside contract")
        return software.line_comments(code)
    return code, "none"


def work(meter, request, targets, parents, approach, node, first, *, flat=False, limit=3,
         policy="bound-v2", choice=plugins.Selection()):
    db, s = meter.log, meter.totals
    validation = [f for f, _ in parents] + targets
    prefix = join(code for _, code in parents) if parents else ""
    limit = LIMITS["calls"] if flat else limit
    contract = Work(node, "generate", version([targets, prefix]), limit)
    if not flat:
        db.send("control", "L2", "L1", "work", **asdict(contract))
    adaptive = not flat and meter.loop == "e5"
    require(not adaptive or policy == "bound-v2", "unsupported repair contract")
    parent_refs = {f["name"]: version(src) for f, src in parents}
    episode = Episode(choice)
    racing = plugins.contest(choice)
    responses = []
    accepted = None
    authorized = True
    feedback, last, trial = None, None, 0

    def attempt(temperature=None):
        nonlocal feedback, last, trial, accepted, authorized
        require(authorized, "trial not authorized")
        authorized = False
        trial += 1
        require(trial <= limit, "trial ceiling")
        meter.remaining()
        meter.guard.check()
        if racing and trial > 1:
            previous, test, _ = episode.pool[-1]
            feedback = episode.repair(test, previous, prefix, targets[0])
        if feedback:
            s["repairs"] += 1
            if parents:
                s["reused"] += len(parents)
            db.send("control", "L1", "L1", "Repair", **feedback["command"])
        if choice.harness in plugins.CONDENSED:
            require(adaptive and len(targets) == 1 and not parents and not approach, "compact scope")
            msg = episode.condense(request, targets[0], feedback)
        elif adaptive and feedback:
            msg = episode.message(request, targets[0], prefix, feedback)
        else:
            msg = context(request, targets, prefix, approach, feedback,
                          "prefix-v1" if flat else policy)
        if racing:
            require(temperature == portfolio.TEMPERATURES[trial-1], "sampling schedule")
            msg = dict(msg, temperature=temperature)
        response = meter.complete("L1", node, msg, 520)
        if racing:
            responses.append(response)
        code, edit = candidate_text(msg, response, prefix, policy, feedback, harness=choice.harness)
        first.setdefault(node, code)
        candidate = join([prefix, code])
        db.send("data", "L0", "L1", "Generated", node=node, trial=trial,
                output=version(code), candidate=version(candidate), edit=edit)
        # A code block can propose only the local test operation.
        require(len(candidate.encode()) <= 24000 and "<|" not in code, "invalid action")
        result = meter.test(node, candidate, validation)
        ok = passes(result, validation)
        if adaptive and (ok or result.get("verdict") == "Fail"):
            observation, decision = episode.observe(result, validation, code, trial, limit, parent_refs)
            db.send("observation", "L1", "L1", "Assessment", observation=observation, decision=decision)
        if ok:
            if not flat and not racing:
                with meter.guard.commit("L1", "accept-"+node):
                    db.send("observation", "L1", "L2", "StageAccepted", node=node,
                            target=version(code), trial=trial)
            accepted = code
            return code
        require(result.get("verdict") == "Fail" and result.get("errors"), "public test unavailable")
        signature = version(result["errors"])
        db.send("observation", "L1", "L1", "Defect", node=node, result=result, trial=trial)
        if racing:
            authorized = trial < limit
            return None
        if adaptive:
            action = decision["action"]
            if action in ("refer-parent", "limit", "stalled"):
                db.send("observation", "L1", "L2", "Escalate", node=node, cause=action,
                        inspect_parents=list(parent_refs), record=version(decision))
                raise Halt("repair "+action, "Blocked" if action == "refer-parent" else "Exhausted")
            feedback = episode.repair(result, code, prefix, targets[0])
        else:
            if not flat and signature == last:
                raise Halt("same unresolved defect", "Exhausted")
            last = signature
            errors = result["errors"][:4]
            feedback = dict(source=code, errors=errors, command=dict(
                node=node, previous=version(code), defects=errors, reuse=version(prefix)))
        authorized = True
        return None

    if racing:
        require(adaptive and not parents and not approach and limit == 3 and len(targets) == 1,
                "DSPy work contract")
        batch = portfolio.batch(choice.optimizer)

        def generate(index, temperature):
            require(index == trial < batch, "rollout order")
            attempt(temperature)
            return responses[index]

        def inspect(index, response):
            require(index == trial-1 and response == responses[index], "candidate drift")
            return episode.pool[index][2]

        prompt = context(request, targets, "", "", None, policy)
        winner, rewards = rollouts.best(prompt["text"], portfolio.TEMPERATURES[:batch], generate, inspect)
        require(trial == batch or (trial < batch and accepted is not None), "incomplete sampling")
        db.send("observation", "L1", "L1", "Selection", **episode.selection(winner, rewards))
        if accepted is None and choice.optimizer == "guide":
            attempt(portfolio.TEMPERATURES[2])
            rewards = [row[2] for row in episode.pool]
            if rewards[-1] > rewards[winner]:
                winner = 2
        db.send("observation", "L1", "L1", "FinalChoice", **episode.selection(winner, rewards))
        result, test, _ = episode.selected
        if accepted is None:
            db.send("observation", "L1", "L2", "Escalate", node=node, cause="limit",
                    inspect_parents=[], record=version(episode.decision))
            raise Halt("repair limit", "Exhausted")
        require(result == accepted and passes(test, validation), "unverified selection")
        with meter.guard.commit("L1", "accept-"+node):
            db.send("observation", "L1", "L2", "StageAccepted", node=node,
                    target=version(accepted), trial=trial)
    else:
        result = plugins.trials(choice, limit, attempt)
    require(accepted is not None and result == accepted, "unverified loop return")
    return accepted


def assemble(plan, parts):
    return join([*parts.values(), plan.get("adapter", "")])


def composition(plan, parts):
    return dict(output=version(assemble(plan, parts)), device="dict-join-v1",
                parents={name: version(code) for name, code in parts.items()})


def supervise(meter, request, specs, plan, states, first, choice):
    accepted, lineage = {}, {}
    approved = meter.log.objects["g2"]
    def visit(node):
        meter.guard.check()
        meter.log.verify()
        require(approved == version(dict(g1=meter.log.objects["g1"], **plan)),
                "changed graph")
        step = plan["steps"][node]
        require(all(states.get(n) == "Accepted" for n in step["deps"]), "dependency")
        require(node not in states and all(lineage[n]["output"] == version(code)
                for n, code in accepted.items()), "stale dependency")
        states[node] = "Running"
        if node == "qa":
            return
        if step["op"] == "compose":
            require(step["deps"] == list(accepted) and accepted.keys() == specs.keys()
                    and step["device"] == "dict-join-v1", "unresolved assembly")
            lineage[node] = composition(plan, accepted)
            meter.log.send("observation", "L1", "L2", "Composed", **lineage[node])
            states[node] = "Accepted"
            return
        require(step["op"] == "generate" and step["contract"] == version(specs[node])
                and step["deps"] == specs[node]["uses"], "changed work contract")
        # Include transitive dependencies in dependency order for testing.
        needed = set(step["deps"])
        for name in reversed(accepted):
            if name in needed:
                needed.update(specs[name]["uses"])
        parents = [(specs[n], accepted[n]) for n in accepted if n in needed]
        code = work(meter, request, [specs[node]], parents, step["approach"], node, first,
                    limit=step["attempts"], policy=plan["normalization"], choice=choice)
        lineage[node] = dict(output=version(code), call=meter.totals["calls"],
                             parents={n: version(accepted[n]) for n in step["deps"]})
        accepted[node] = code
        states[node] = "Accepted"
    require(plan["plugins"] == plugins.manifest(choice), "unapproved selection")
    plugins.run_graph(choice, plan, visit)
    require(states.get("qa") == "Running" and accepted.keys() == specs.keys(), "incomplete module")
    return assemble(plan, accepted), lineage


def baseline(meter, request, specs, first):
    """Flat agent with complete instructions, editable module, tool and error history."""
    return work(meter, request, list(specs.values()), [], "", "module", first, flat=True)
