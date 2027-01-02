"""L3/L2 policy for constructing a scoped measurement, review and writing graph."""
from decimal import Decimal
import re

from ..plant import Halt, decode, digest, require, version
from ..resources import Device, Need
from . import instruments as io, tables
from .session import allowance

SLOT = "studio/measurements.json"
APPROVED = "71dbcc8c6811fdbb5ec1ee895057e439fefd4354dab80369208411063df6cc2e"
RELATE = Need("relate", "table", "observation/1", "within-column/1", "production")


def memory(cell, order):
    raw = cell.guard.pins.raw[SLOT]
    bank = decode(raw)
    require(digest(raw) == APPROVED and bank["schema"] == "measurement.history/1"
            and bank["equipment"] == version([cell.model.profile, cell.inference_limits]),
            "unapproved measurement history")
    return [row for row in bank["events"] if row["input"] != version(order)
            and bool(row["csv"]) == any(k.endswith(".csv") for k in order["files"])
            and row["device"] == "measure-"+row["method"]+"/1"
            and tables.DEVICES[row["method"]].identity == "measure-"+row["method"]+"/2"]


def relations(order, entry, ref):
    """No cross-column aggregation. Differences are facts about values, not unit semantics."""
    result = tables.retrieve(order, entry, ref)
    rows = result["rows"]
    cards = []
    for i, column in enumerate(result["columns"]):
        values = [r[i] for r in rows]
        if len(rows) < 2 or not all(type(v) in (int, float) for v in values):
            continue
        # Fixed precision contract. Don't publish rounded relations as exact.
        if any(not re.fullmatch(r"-?\d{1,19}(\.\d{1,6})?", str(v)) for v in values):
            continue
        numbers = [Decimal(str(v)) for v in values]
        ranking = sorted(range(len(rows)), key=lambda n: -numbers[n])
        def label(n):
            return f"row {n+1} ({rows[n][0]}) = {values[n]}"
        cards.append(dict(column=column, descending=[label(j) for j in ranking],
                          adjacent_differences=[str(numbers[a]-numbers[b])
                                                for a,b in zip(ranking, ranking[1:])]))
    return dict(parent=ref, scope="order and differences of observed values only", columns=cards)


DEVICE = Device("relations/1", RELATE, frozenset({"L1"}), relations)


def choose(order, prior, failures):
    # Capability and observed failures, never business labels. Transferred warnings
    # influence equipment order, not the validity of any particular claim.
    n = sum(k.endswith(".csv") for k in order["files"])
    # Cold start on a flat file favours procedural work. For cross-source
    # joins and document metadata try declarative projection first.
    scores = {"sql": int(n != 1), "python": int(n == 1)}
    for row in prior:
        scores[row["method"]] += int(row["selected"] and row["delivered"])
        scores[row["method"]] -= int(sum(v for k,v in row["signals"].items() if k != "sensitive") >= 2)
    if failures:
        return 'python' if failures[-1] == 'sql' else 'sql'
    return max(scores, key=scores.get)


def plan(cell, order, ws, left, prior, failures):
    action = choose(order, prior, failures)
    cold = choose(order, [], failures)
    item = dict(action=action, cold=cold, prior=[r["receipt"] for r in prior], failed=list(failures))
    cell.log.send("control", "L3", "L2", "Route", proposal=item, budget=left,
                  state=version(ws.__dict__), stagnation=ws.repeated)
    return action


def review(brief, data, infer, *, complete=False):
    if complete:
        from .pattern import view
        code, observed = data["program"], io.compact(view(data["result"], 1400))
    else:
        code, observed = data["program"][:1500], io.compact(data["result"])[:1300]
    text = (brief+"\nA proposed table came from this program:\n"+code+
            "\nActual output:\n"+observed+
            "\nReview ONLY table correctness against the request, including headers, units, source "
            "coverage, filters and ordering. Removal sensitivity is not proof. If there is a "
            "specific defect set action to replace and state a correction. Otherwise keep. "
            "In focus list the customer's report obligations. No speculative numbers.")
    props = dict(action=dict(type="string", enum=["keep","replace"]), reason=dict(type="string"),
                 focus=dict(type="string"))
    message = dict(format="json", text=text, schema=dict(type="object", required=list(props),
                   additionalProperties=False, properties=props))
    response = infer("scrutinize", "L3", message, 240)
    try:
        item = decode(response.encode())
        if (type(item) is dict and item.keys()==props.keys() and item["action"] in ("keep","replace")
                and all(type(s) is str and "<|" not in s for s in item.values())):
            version(item)
            return item
    except (Halt, ValueError, RecursionError):
        pass
    return dict(action="unknown", reason="no usable review", focus="")


def evidence(cell, order, ws, name, dispatch):
    ref = ws.available()[name]
    entry = ws.observations[name]
    args = (order, entry, ref)
    cards = dispatch("relate", "L1", lambda: cell.tool("L1", RELATE, *args), args)
    require(cards["parent"] == ref, "unbound relation")
    ws.record("relate", ref, cards)
    return cards


def handoff(cards):
    """Only linked observations enter the new context. No free-text reviewer claims."""
    lines = []
    for card in cards["columns"]:
        for a,b,gap in zip(card["descending"][:-1],card["descending"][1:],
                           card["adjacent_differences"],strict=True):
            line = f'{card["column"]}: {a} minus {b} gives {gap}'
            if sum(map(len,lines))+len(line)+len(lines) > 1400:
                break
            lines.append(line)
    if not lines:
        return ""
    return ("\nVerified arithmetic within the table. Rows below are in descending order "
            "WITHIN each named column. Use only relevant comparisons in the right units.\n"+
            "\n".join(lines))


def unsupported(product, table, cards, context):
    def numbers(txt):
        return set(re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?(?!\w)",txt.replace(",", "")))
    text = decode(product.encode())["report.txt"]
    allowed = numbers(context)
    allowed.update(str(x) for row in table["rows"] for x in row)
    allowed.update(x for item in cards["columns"] for x in item["adjacent_differences"])
    return sorted(numbers(text)-allowed)


def measurement_brief(mode, brief):
    # Keep every G1 clause for measurement and review. The writer gets the original.
    if mode == "coverage":
        return ("Produce the entire requested table before making any recommendation. "
                "Check which records each column must include. A restriction on one "
                "measure need not apply to another.\n" + brief)
    return brief


def supervise(cell, order, ws, brief, infer, dispatch, exercise):
    from .desk import measure, compose
    prior = memory(cell, order)
    failures, intent = [], "Calculate the table from all applicable records using the source definitions."
    chosen = None
    prediction = None
    analysis = measurement_brief(cell.mode, brief)
    if cell.mode in ("split","revisit"):
        from . import obligations
        request = order["request"]
        proposal = infer("allocate", "L3", obligations.ask(request), 96)
        selected = obligations.bind(request, proposal)
        analysis = obligations.focus(brief, request, selected)
        ws.record("allocate", version(request), selected)
        cell.log.send("control", "L3", "L2", "Allocation", selection=selected,
                      context=version(analysis), budget=allowance(cell))
    if cell.mode == "pattern":
        from . import pattern
        chosen = pattern.solution(cell, order, brief, ws, infer, dispatch, review)
    for turn in range(4):
        if chosen or (cell.mode == "pattern" and cell.totals["plan_calls"] >= cell.plan_ceiling):
            break
        left = allowance(cell)
        if left["calls"] < 3 or left["tools"] < 3 or left["tokens"] < 4096:
            break
        if cell.mode=="stress" and (cell.totals["plan_calls"]>=cell.plan_ceiling or
                left["tokens"]<8192 or left["output"]<1300):
            break
        op = plan(cell, order, ws, left, prior, failures)
        measure(cell, order, ws, analysis, dict(op=op, intent=intent), infer, dispatch)
        name = next(reversed(ws.observations))
        entry = ws.observations[name]
        if name not in ws.available():
            failures.append(op)
            intent = "Change method. Check table requirements from source. Do not copy the failed program."
            continue
        if cell.totals["plan_calls"] >= cell.plan_ceiling or allowance(cell)["calls"] < 2:
            break
        review_note = review(analysis, entry["data"], infer)
        ws.record("review", entry["ref"], review_note)
        if review_note["action"] == "keep":
            if cell.mode=="stress":
                from . import perturb
                left = allowance(cell)
                if not prediction:
                    reason = "reserve"
                    if not perturb.options(order):
                        reason = "no numeric field"
                    elif (left["calls"]>=2 and left["tools"]>=2 and left["tokens"]>=5500
                          and left["output"]>=566 and cell.totals["plan_calls"]<cell.plan_ceiling):
                        prediction = perturb.hypothesis(brief, order, infer)
                        reason = "selected" if prediction else "no usable nomination"
                    ws.record("prediction",version(order),dict(reason=reason, proposal=prediction))
                if prediction:
                    require(left["tools"]>=2,"insufficient contrast budget")
                    if not perturb.check(cell,ws,order,name,prediction,dispatch):
                        key = prediction["field"]
                        why = ws.withdrawn[name]["reason"]
                        cell.log.send("observation","L2","L3","Reopen measurement",
                                      cause=why, source=entry["ref"], field=key)
                        intent = ("Rebuild. Field contrast was "+why+" for "+key+
                                  ". Recheck how source values determine the result. "
                                  "Possible rule to verify: "+prediction["rule"])
                        if len(ws.withdrawn)>1:
                            failures.append(op)
                        continue
            chosen = name
            break
        # A suspect table stays in G3, never used as accepted evidence.
        failures.append(op)
        intent = "Re-examine the source. A possible defect was: "+review_note["reason"]
    require(chosen, "no reviewed measurement")
    entry = ws.observations[chosen]
    table = entry["data"]["result"]
    left = allowance(cell)
    numeric = len(table["rows"]) > 1 and any(type(v) in (int, float) for v in table["rows"][0])
    derive = numeric and left["tools"] >= 2
    cell.log.send("control", "L3", "L2", "Route", proposal=dict(action="derive" if derive else "write",
                  source=entry["ref"]), budget=left, state=version(ws.__dict__), stagnation=ws.repeated)
    cards = evidence(cell, order, ws, chosen, dispatch) if derive else dict(columns=[])
    advice = handoff(cards)
    for attempt in range(3):
        if min(allowance(cell)[k] for k in ("tools","calls")) < 1:
            break
        if attempt:
            cell.totals["repairs"] += 1
        compose(cell, order, ws, chosen, brief, infer, exercise, advice)
        product = ws.shelf[ws.current["name"]]
        extra = unsupported(product, table, cards, brief)
        ws.record("inspect figures", version(product), dict(untraced=extra))
        if ws.ready and (not extra or attempt):
            break
        if extra:
            advice += ("\nRecheck these numbers against the sources or show a justified calculation: "
                       +io.compact(extra)[:320]+". Treat the previous report as fallible.")
