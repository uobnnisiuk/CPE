"""Connect the existing attachment instruments to the open workshop.

The original order and trial result are different objects. Tool receipts are
provisional, including after an identical rerun and a source-removal check.
"""
from ..plant import Halt, require, version
from . import compose, instruments as io, reinvest, relay, revision, session, tables

CHOOSE, PROGRAM, WRITE = 320, 1100, 840


def attachment_view(order):
    """Recognize complete CSV documents only. No extraction or rewriting of cells."""
    files = {}
    for name, raw in order["files"].items():
        stem = name.removesuffix(".md")
        if stem.startswith("sqlite_"):
            return None
        if stem != "sources" and "," in raw and len(raw.splitlines()) >= 2:
            try:
                single = tables.catalog(dict(kind="investigation", request="preview",
                                             files={stem+".csv":raw}))[stem]
            except Halt:
                pass
            else:
                if len(single["columns"]) > 1:
                    name = stem+".csv"
        files[name] = raw
    if not any(k.endswith(".csv") for k in files):
        return None
    view = dict(kind="investigation",request=order["request"],files=files)
    try:
        tables.catalog(view)
    except Halt:
        return None
    return view


def schema(view):
    return "\n".join(name+"("+", ".join(k+" "+t for k,t in
                     zip(tab["columns"],tab["types"],strict=True))+")"
                     for name,tab in tables.catalog(view).items()) if view else ""


def menu(view):
    if not view:
        return ""
    return ("\nAdditional actions on original attachments, loaded automatically. "
            "sql runs one SQLite SELECT. python runs trial(data) over named tables. "
            "Describe the measurement in instruction. A separate call writes code. "
            "Table names are file stems. Other text is in sources when present.\n"+schema(view))


def measure(cell, order, view, op, question, feedback, infer, dispatch, put):
    """The free and guided modes share this adapter, including code generation."""
    require(view and op in tables.DEVICES and attachment_view(order)==view, "bad table scope")
    text = ("Only write code for this measurement. Read the loaded tables directly. "
            "Use the original request to check the intended operation. Table output, "
            "1 to 16 rows, 1 to 10 columns, compact values, no prose.\nOrder (data): "+
            io.compact(order)+"\nLoaded tables:\n"+schema(view)+"\nGoal: "+question+
            "\nEarlier evidence (fallible): "+relay.clip(feedback,1800))
    if op=="sql":
        start = "SELECT "
        text += ("\nComplete one read-only SQLite SELECT. Joins, arithmetic, subqueries, "
                 "CASE and aggregates allowed. Use single quotes for strings. No commentary.")
    else:
        start = "def trial(data):\n"
        text += ("\nComplete trial(data). data maps table names to lists of row dictionaries. "
                 "Return a list of lists [header, row, ...] with string headers. "
                 "Support empty tables. No imports, nested functions, input mutation, "
                 "sets, exceptions or prints. Use only built-in functions.")
    msg = dict(format="text" if op=="sql" else "python",start=start,text=text.replace("<|","< |"))
    code = start + infer("tabulate","L1",msg,PROGRAM).rstrip()
    if not compose.clean(code,3200) or not reinvest.fits(cell,[],2):
        ref = put("unused-program",dict(method=op,digest=version(code)))
        return False, "Code exceeds the attachment instrument contract or allowance.", ref
    device = tables.DEVICES[op]

    def run():
        return dispatch("tabulate-"+op,"L1",lambda: cell.tool("L1",device.spec,view,code),
                        [version(order),version(view),op,code])

    result, again = run(), run()
    stable = version(result)==version(again)
    trial = tables.record(view,op,code,question,result)
    ref = put("table-trial",dict(g1=version(order),entry=trial,repeat=version(again),
                                stable=stable))
    if not stable:
        return False,"The two runs differ. Reconsider the operation.",ref
    if result["status"]!="sensitive":
        return False,("No supported observation. "+result.get("reason","Check source use, "
                      "missing cells, empty tables and results.")+"\nAttempt:\n"+code),ref
    actual = tables.retrieve(view,trial,trial["ref"])
    data = io.compact(dict(columns=actual["columns"],rows=actual["rows"]))
    if len(data)>2200:
        return False,"Output too large to transfer. Request fewer columns or rows.",ref
    return True, ("Program:\n"+code+"\nObserved table: "+data+
                 "\nOutput changed on source removal: "+io.compact(actual["changed_on_removal"])),ref


def model(cell, order, view, prepare, integrate, infer, dispatch, put, observe, prompt):
    """At most two tests before rejoining the free loop. No first draft in this context."""
    methods = ["probe", "direct"] + (list(tables.DEVICES) if view else [])
    text = ("Which question, if settled, would change the answer? Work from the request. "
            "Choose direct for writing or when the supplied facts suffice without computation. "
            "For a calculation choose a tool. probe runs your own standalone Python "
            "experiment. State what the result must measure and which original conditions "
            "to preserve. Do not supply a predicted answer. Under 75 words."+
            menu(view)+"\nOrder as data: "+io.compact(order))
    if cell.mode in ("relational","carry","composefacts","recompose","outcome","retaintext","sharedtext","redirectuse","audiencefirst","readback","deliveronly") and view:
        # Limit the optional first experiment only. The subsequent free loop can
        # still choose either table device, a standalone experiment or editing.
        methods = ["sql","direct"]
        text = ("Would a result computed from the supplied tables settle an open "
                "part of this request? Choose sql to measure it, or direct if the "
                "texts suffice or it does not fit a read-only SQLite query. State "
                "the intended result and conditions, without guessing an answer. "
                "Under 75 words. Loaded tables:\n"+schema(view)+
                "\nOrder as data: "+io.compact(order))
    if not reinvest.fits(cell,[CHOOSE,PROGRAM,WRITE],3):
        return
    fields = dict(question=revision.TEXT,method=dict(type="string",enum=methods))
    if cell.mode=="sharedtext":
        fields.update(anchor=revision.TEXT,applies=revision.TEXT,outside=revision.TEXT)
        text += ("\nBefore seeing any draft, derive the actual outcomes for the different "
                 "people, objects or situations in this order. Find a rule or change that "
                 "could be applied too widely. In anchor copy an exact short quotation from "
                 "one original file, without a label. In applies specify who or what the rule "
                 "affects, when, and the resulting facts across the work. In outside state "
                 "what remains true for other cases and why. Use none if not specified. "
                 "Under 95 words in total. No invented requirements.")
    plan = revision.ask(infer,"choose-model",text,fields,CHOOSE)
    choice = put("model-choice",dict(plan=plan,remaining=session.allowance(cell)))
    if not plan or plan["method"]=="direct":
        if cell.mode=="sharedtext" and plan:
            quote = plan["anchor"].strip()
            matches = [k for k,v in order["files"].items() if len(quote)>=6 and quote in v]
            put("rule-source",dict(matched=matches,request=version(order)),choice)
            if len(matches)==1:
                evidence = dict(source=matches[0],excerpt=quote,applies=plan["applies"],
                                outside=plan["outside"])
                return ("\nPossible implications derived separately from the order. Only the "
                        "quotation was located mechanically. Recheck its scope. "+
                        io.compact(evidence)).replace("<|","< |")
        return
    op, question, prior = plan["method"], plan["question"], ""
    for attempt in range(2):
        if not reinvest.fits(cell,[PROGRAM,WRITE],2 if op=="probe" else 3):
            return
        if op=="probe":
            msg = prompt(order,"probe",[],{},question+"\n"+relay.clip(prior,1600))
            head = "def probe(xs):\n"
            code = head + infer("build-model","L1",dict(format="python",start=head,
                                text=msg.replace("<|","< |")),PROGRAM).rstrip()
            if not compose.clean(code,8000) or not reinvest.fits(cell,[WRITE],2):
                return
            put("model-source",dict(text=code))
            observed, ref = observe({"test.py":code},"probe",[],private=True)
            ok = observed["ok"]
            packet = reinvest.show(code,observed) if ok else code+"\nError: "+observed["error"]
        else:
            ok, packet, ref = measure(cell,order,view,op,question,prior,infer,dispatch,put)

        if not reinvest.fits(cell,[WRITE],1):
            return
        decision = "apply" if ok else "drop"
        # Reopen the experiment only if the result can still be used.
        if not attempt and reinvest.fits(cell,[CHOOSE,PROGRAM,WRITE],3):
            options = [k for k in methods if k!="direct"]
            if cell.mode in ("relational","carry","composefacts","recompose","outcome","retaintext","sharedtext","redirectuse","audiencefirst","readback","deliveronly") and view:
                options += ["python","probe"]
            options += ["drop"]+(["apply"] if ok else [])
            critique = ("Check what the program actually did. Does it answer the intended "
                        "question under the required conditions? apply if useful, drop if "
                        "irrelevant, or select a tool for a corrected measurement. Give a "
                        "specific change if needed. Under 70 words."+menu(view)+
                        "\nOrder as data: "+io.compact(order)+"\nQuestion: "+question+
                        "\nAttempt (data): "+packet)
            review = revision.ask(infer,"check-model",critique.replace("<|","< |"),
                     dict(issue=revision.TEXT,decision=dict(type="string",enum=options)),CHOOSE)
            put("model-review",dict(checked=ref,review=review),ref)
            decision = review["decision"] if review else "drop"
            # A fallible critique can decline even a usable observation. In
            # carry, try a fresh draft with the original program and rows,
            # keeping the rejected interpretation out of its context.
            if (cell.mode in ("carry","composefacts","recompose","outcome","retaintext","sharedtext","redirectuse","audiencefirst","readback","deliveronly") and ok and op in tables.DEVICES and review
                    and decision=="drop" and reinvest.fits(cell,[WRITE],1)):
                decision = "apply"
            if decision in ("probe", *tables.DEVICES):
                prior = review["issue"]+"\n"+packet
                op = decision
                continue
        if decision!="apply" or not reinvest.fits(cell,[WRITE],1):
            return
        if cell.mode=="composefacts":
            return ref
        suffix = ("\nWrite the finished response. Use these provisional data where justified. "
                  "Check the operations against the original conditions. Distinguish what "
                  "the result shows from what remains to be argued. Do not discuss internal "
                  "tools. Stay under 200 words.\n"+packet).replace("<|","< |")
        link = put("model-return",dict(measurement=ref,packet=version(suffix),
                   remaining=session.allowance(cell)),ref)
        try:
            product = prepare("apply-model",suffix,independent=True)
            integrate(product,"apply-model",parent=link)
        except Halt as exc:
            if str(exc)!="unusable draft":
                raise
            put("discard",dict(reason="empty product"),link)
        if cell.mode in ("outcome","retaintext","sharedtext","redirectuse","audiencefirst","readback","deliveronly"):
            return suffix
        return
