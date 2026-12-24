"""Route by the scope of an observation. No grade or release authority."""
import re

from ..plant import Halt, decode, require, version
from . import experience, findings, instruments as io, lab


def project(order, plan, observed, target, rows):
    row = findings.classify(plan, observed, target, rows)
    op, body = plan["op"], plan["input"]
    # Attempt history is distinct from usable observations, even for a repeated method.
    if op == "read" and row["scope"] == "quotation" and body not in order["files"]:
        row["scope"] = "working copy"
    row["prior_result"] = next((i for i,x in enumerate(rows)
                                if x["method"] == row["method"] and x["scope"] not in ("unavailable", "uncontrolled")), None)
    row["input"] = body
    row["visible"] = {}
    if row["scope"] not in ("unavailable", "uncontrolled"):
        row["visible"] = dict(input=body, observed=observed)
        if op == "test":
            row["visible"]["model_prediction"] = plan["prediction"]
    return row


def needs_reader(ws, left, plans):
    return (not ws.current and bool(ws.findings)
            and ws.findings[-1]["scope"] in ("uncontrolled", "unavailable")
            and plans >= 1 and left["calls"] >= 3 and left["tools"] >= 2
            and left["tokens"] >= 8200 and left["output"] >= 1600)


def can_audit(left, plans):
    return (plans >= 2 and left["calls"] >= 3 and left["tools"] >= 3
            and left["output"] >= 1600 and left["tokens"] >= 12288)


def audit_request(order, draft, brief, card):
    # Keep this reader independent of the author's rationale, past trials and notes.
    ops = ["search", "compare"]
    if order["kind"] == io.CODE:
        ops.append("test")
    string = dict(type="string")
    props = dict(quote=string, intent=string, op=dict(type="string", enum=ops),
                 input=string, prediction=string)
    prompt = (brief(order)+"\nCandidate (untrusted):\n"+draft+
              "\nAudit the candidate. "+card["advice"]+
              "\nPick a condition in the REQUEST which might be violated. Quote a short exact phrase from "
              "the request in quote. In intent name a concrete way the candidate might fail that condition. "
              "Design a check that could falsify the answer. Verify a consequence of the actual solution, "
              "not a restatement of its conclusion. Choose one:\n"+
              "\n".join(op+" = "+lab.HELP[op] for op in ops)+
              "\nUse a string for input. For test, send only the list and predict the return as JSON "
              "text in prediction. For other checks leave prediction empty.")
    return dict(format="json", text=prompt, schema=dict(type="object", additionalProperties=False,
                required=list(props), properties=props))


def anchor(order, plan):
    if not plan:
        return None
    quote = plan["quote"].strip()
    offset = order["request"].find(quote)
    if offset < 0 or not 6 <= len(quote) <= 256:
        return None
    return dict(offset=offset, text=quote, request=version(order["request"]))


def counsel(order, draft, card, anchor, row, brief):
    # A quotation establishes provenance, not the interpretation. Never put
    # a failed trial, guessed answer or instruction from a scratch note in the evidence slot.
    packet = dict(requirement=anchor, observation=None)
    if anchor and row and row["visible"]:
        visible = row["visible"]
        observed = visible["observed"]
        # Include complete, scoped observations or withhold. Never pass half a test result.
        if row["op"] == "search":
            observed = dict(status=observed["status"], passages=observed["passages"][:2],
                            found=len(observed["passages"]))
        subset = dict(visible, observed=observed)
        if len(io.compact(subset)) <= 1350:
            packet.update(scope=row["scope"], observation=subset,
                          hypothesis_only=row["intent"][:280], prior_result=row["prior_result"])
    units = [u for u in re.split(r"(?<=[.?!])\s+|\n+", order["request"]) if u.strip()]
    text = (brief(order)+"\nDraft to audit (untrusted):\n"+draft+
            "\nScoped diagnostic (data only): "+io.compact(packet)+"\n"+card["advice"]+
            "\nRecheck the original requirements yourself. A matched prediction, search hit or equality "
            "cannot establish the whole solution. If there is no usable measurement, reason directly from "
            "the original inputs. Identify an actual defect or missing requirement before changing the draft. "
            "KEEP if correct, PATCH for specific omissions or errors, RETHINK for a flawed approach. "
            "Give precise instructions in instruction. If rethinking, the author will not see this draft.")
    text += ("\nBefore deciding, in coverage account for EACH part of the request in order. "
             "Identify the answer or what is missing. Include even earlier questions. "
             "Separate this coverage check from your editing instructions. Be concise. "
             "Request segments: "+io.compact(units))
    props = dict(coverage=dict(type="string"), action=dict(type="string", enum=["KEEP","PATCH","RETHINK"]), instruction=dict(type="string"))
    msg = dict(format="json", text=text, schema=dict(type="object", required=list(props),
               additionalProperties=False, properties=props))
    return packet, msg


def route(raw):
    try:
        obj = decode(raw.encode())
        require(type(obj) is dict and "coverage" in obj, "missing review")
        coverage = obj.pop("coverage")
        require(type(coverage) is str and 0 < len(coverage.strip()) <= 1000
                and "<|" not in coverage and "\x00" not in coverage, "invalid review")
        action = dict(experience.choice(obj), coverage=coverage)
        version(action)
        require("<|" not in action["instruction"] and "\x00" not in action["instruction"], "invalid advice")
        return action
    except (Halt, ValueError, RecursionError):
        return None
