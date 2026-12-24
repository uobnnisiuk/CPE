"""Turn a solution idea into a working object before writing the deliverable."""
from ..plant import encode, require, version
from ..resources import Device, Need
from . import differential, instruments as io, links, session
from .work import content


def explore(source):
    # No expected output, candidate product or supplied answer goes to the worker.
    arg = "_adapter_input" if source.startswith("def trial(_adapter_input):") else "xs"
    spec = dict(name="trial", args=[arg], uses=[], probes=[[]])
    a, b = [differential._observe(source, spec) for _ in range(2)]
    report = dict(scope="one model-designed calculation, not a proof or QA", runs=2,
                  source=version(source))
    if encode(a) != encode(b) or a[1]:
        return dict(report, status="unavailable", error=a[1] or "unstable")
    value = a[0][0]
    if "error" in value or value.get("value") in (None, [], {}):
        return dict(report, status="unavailable", error=value.get("error", "no example"))
    if len(io.compact(value)) > 1050:
        return dict(report, status="unavailable", error="summarize inside trial")
    return dict(report, status="observed", result=value["value"])


DEVICE = Device("scratch-search/1", Need("enumerate", "sandbox", "trial/1", "observation/1",
                                        "production"), frozenset({"L1"}), explore)


def strategy(order, infer):
    prose = order["kind"] == "writing"
    routes = ["outline", "direct"] if prose else ["compute", "direct"]
    method = (
        "Choose outline to design the story before writing. Who reads this, what should they do, "
        "and what details make this memorable? Consider a useful opening and a concrete ending. "
        "Plan one sentence per idea. Name the source for each. Watch exceptions and superseded facts."
        if prose else
        "Choose compute if a finite example, search for a witness, or nontrivial arithmetic would help. "
        "Otherwise choose direct. Define variables and translate each premise into an equation or test. "
        "Separate sufficient from necessary. For an existence claim seek a construction. "
        "For a universal claim seek a counterexample or a general derivation. Address every part.")
    fields = dict(route=dict(type="string", enum=routes), plan=dict(type="string"))
    text = session.brief(order)+"\nDesign a solution. "+method+" Give a concrete plan in under 140 words."
    sample = infer("represent", "L3", dict(format="json", text=text, schema=links.format_object(fields)), 350)
    choice = links.read_reply(sample, fields)
    if (not choice or choice["route"] not in routes or not clean(choice["plan"], 1350)):
        return dict(route="direct", plan="Start afresh from the request.")
    return choice


def clean(s, limit):
    return type(s) is str and 0 < len(s) <= limit and s.strip() and "<|" not in s and "\x00" not in s


def compute(context, infer, use, ws, *, assisted=False):
    from . import maker
    header = "def trial(xs):\n"
    text = (context+"\nWrite a short Python computation to HELP solve the problem. "
            "Derive, do not assume, the answer. Search systematically if needed. "
            "Check all conditions by calculation. Return a small list or dict of relevant quantities "
            "with labels, not a tuple or prose. Use integer arithmetic when possible. "
            "Complete the given function; ignore xs (empty list). Use simple loops, arithmetic, "
            "range, sum, min, max, sorted, len, abs, list.append only. No imports, print or helpers.")
    if assisted:
        header = "def trial():\n"
        text = text.replace("ignore xs (empty list)", "it takes no arguments, set all inputs inside")
    for i in range(2):
        raw = infer("calculate", "L1", dict(format="python", start=header, text=text), 600)
        program = raw if raw.lstrip().startswith(header.strip()) else header + raw
        if assisted:
            program = maker.bind(raw)
        if not clean(program, 4500):
            break
        result = use(program)
        ws.record("enumerate", ws.remember("p", program), result)
        if assisted:
            program = program.replace("def trial(_adapter_input):", "def trial():", 1)
        if result["status"] == "observed":
            return ("\nScratch algorithm:\n"+program[:1800]+"\nActual return: "+io.compact(result)+
                    "\nRecalculate the relevant quantities from these values under the ORIGINAL premises. "
                    "Use a valid witness explicitly. Discard invalid ones. Do not refer to tools.")
        text = (context+"\nPrevious search failed: "+io.compact(result)+"\n"+program[:1100]+
                "\nTry a simpler different calculation. Complete the given function, ignore xs, "
                "no imports or helpers. Return a short list of numbers.")
        if assisted:
            text = text.replace("ignore xs", "take no arguments, define all needed values inside")
    return "\nNo usable measurement. Solve from first principles."


def board(order, text):
    # Each sentence carries its own author-selected evidence before rendering.
    sentence = links.format_object(dict(sentence=dict(type="string"),
        sources=dict(type="array", items=dict(type="string", enum=sorted(order["files"])),
                     minItems=1, maxItems=len(order["files"]))))
    schema = links.format_object(dict(lines=dict(type="array", items=sentence, minItems=1, maxItems=8)))
    return dict(format="json", schema=schema, text=text+
                "\nCompose the finished piece as an ordered list. Aim for 60-75 words in total "
                "unless the request is stricter. Each sentence field holds plain English prose, "
                "including final punctuation. No brackets in it. Put the filenames that actually "
                "support that sentence in sources. Use at least two different files overall.")


def render(order, raw):
    data = links.read_reply(raw, ["lines"])
    if not data or type(data["lines"]) is not list or not 1 <= len(data["lines"]) <= 8:
        return None
    lines = []
    for row in data["lines"]:
        if type(row) is not dict or row.keys() != {"sentence","sources"}:
            return None
        body, refs = row["sentence"], row["sources"]
        if (not clean(body, 800) or len(body.splitlines()) != 1 or "[" in body or "]" in body
                or type(refs) is not list or not 1 <= len(refs) <= len(order["files"])
                or not all(type(f) is str and f in order["files"] for f in refs)):
            return None
        lines.append(body.strip()+" "+" ".join("["+f+"]" for f in dict.fromkeys(refs)))
    return "\n".join(lines)+"\n"


def run(cell, order, infer, dispatch, exercise):
    require(order["kind"] in ("argument","writing"), "work type")
    ws = session.Workspace()

    def route(action):
        cell.log.send("control","L3","L2","Route",proposal=dict(action=action),
                      budget=session.allowance(cell),state=version(ws.__dict__))

    route("represent")
    from . import maker
    assisted = cell.mode == "make"
    choice = maker.commission(order, infer) if assisted else strategy(order, infer)
    ws.record("note", ws.remember("n", choice["plan"]), dict(text=choice["plan"],route=choice["route"]))
    route(choice["route"])
    context = session.brief(order)+"\nTentative working plan, not facts:\n"+choice["plan"]
    if choice["route"] == "compute":
        def use(code):
            return dispatch("enumerate", "L1", lambda: cell.tool("L1", DEVICE.spec, code), code)
        context += compute(context, infer, use, ws, assisted=assisted)
    if order["kind"] == "argument":
        context += ("\nGive the reader the reasoning. Explain why the construction works or how "
                    "each step follows. Deal with the draft and all subquestions. "
                    "Use simple notation, no Markdown. Answer only, within 200 words.")
    typed = choice["route"] == "outline"
    layout = ""
    for attempt in range(3):
        route("realize" if not attempt else "redraft")
        feedback = ""
        if ws.current:
            feedback = "\nRevise this draft:\n"+ws.context()+"\nAddress the defects. Return a full replacement."
        message = board(order, context+feedback) if typed else dict(format="text", text=context+feedback)
        if assisted:
            if typed:
                message = maker.sentence_count(order, message)
            if layout:
                message["text"] += "\n"+layout
        raw = infer("revise" if ws.current else "draft", "L1", message, 800)
        draft = render(order, raw) if typed else raw
        if not clean(draft, 7500):
            cell.totals["rejected"] += 1
            typed = False
            continue
        body = content(draft, order)
        if ws.current:
            cell.totals["repairs"] += 1
        ws.save(body, exercise(body))
        if ws.ready:
            layout = maker.advice(order,body) if assisted else ""
            if not layout:
                break
            ws.record("layout", version(body), layout)
    require(ws.current, "no candidate")
    first = ws.shelf["v1"]
    final = ws.shelf[ws.current["name"]]
    return dict(first=first, current=final, changed=first!=final, diagnostic=ws.current["check"],
                challenge=None, workspace=ws.__dict__, terminal="submit" if ws.ready else "limit")
