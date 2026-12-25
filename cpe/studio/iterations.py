"""An order-local trial book. Selection is provisional. Hidden exams are never queried."""
from time import monotonic_ns

from ..plant import require, version
from . import compose, experience, instruments as io, links, maker, rehearsal, session
from .lineage import Lineage
from .work import content

MODES = ("resample", "accumulate", "isolate", "discover", "occlude", "longtrial", "exhibit", "spacious", "pieces", "weave", "recover","frontier","amend","outline","relate","deduce","recount","align","ladder")


def prior(book):
    """Hand back a working version and the last unsuccessful direction, with scope."""
    if not book:
        return ""
    last = book[-1]
    chosen = book[last["selected"]-1]
    draft = chosen["text"]
    notes = ["Prior proposal, untrusted:\n"+draft if len(draft)<=2300
             else "Prior proposal withheld due to length."]
    notes.append("Public screen only: "+io.compact(chosen["screen"])[:620])
    if chosen is not last:
        notes.append("Another attempt was not selected. Last screen: "+io.compact(last["screen"])[:410])
    if last["lesson"]:
        notes.append("Previous investigation (may be wrong): "+last["lesson"])
    if last["repeat"]:
        notes.append("This direction has repeated. Change representation or method.")
    return "\n"+"\n".join(notes)


def plan(order, recall, infer, use):
    kind = order["kind"]
    brief = session.brief(order)
    if kind == "argument":
        aim = ("\nConstruct an independent check of a pivotal claim. Write the body of a no-argument "
               "Python function. Recompute from the actual givens. Return a small numeric list or "
               "labelled dict showing intermediates, a counterexample or a witness. Do not return a "
               "predicted answer or prose. Simple loops, arithmetic, range, min, max, sum, "
               "list.append only. No imports. Check all relevant cases or vary an assumption.")
        start = "def trial():\n"
        context = brief + recall + aim
        raw = infer("experiment","L1",dict(format="python", start=start, text=context),420)
        source = maker.bind(raw)
        if not compose.clean(source,1550):
            return "No measurement. Use a direct argument.", dict(method="unusable")
        result = use(source)
        report = dict(method="calculate",source=source,observation=result)
        if result["status"]!="observed" or type(result["result"]) not in (int,float,list,dict):
            return "No usable numeric measurement. Change the method.", report
        note = (source.replace("def trial(_adapter_input):",start.strip(),1)+
                "\nReturned "+io.compact(result["result"]))
        return note, report
    card = experience.recall(kind==io.CODE)
    channels = dict(risk=dict(type="string"), evidence=dict(type="string"),
                    approach=dict(type="string",enum=["preserve","replace"]), method=dict(type="string"))
    text = (brief + recall + "\n"+card["advice"]+
            "\nDecide what is most likely to go wrong or already went wrong. Identify one risk, "
            "quote a complete relevant clause exactly from one source file, choose whether to "
            "preserve working parts or replace the approach, and give an actionable method. "
            "Return risk, evidence (exact quote only), approach, method. Under 25 words each.")
    raw = infer("design", "L1", dict(format="json", text=text, schema=links.format_object(channels)),245)
    data = links.read_reply(raw,channels)
    if not data or not all(compose.clean(s,350) and s.strip() for s in data.values()):
        return "Use a different approach based on the request.",dict(method="unusable",card=card)
    quote = data["evidence"].strip()
    matches = [k for k,s in sorted(order["files"].items()) if len(quote)>=8 and quote in s]
    fact = ({"passage":quote,"in":matches} if matches else {"passage":"unconfirmed; consult originals"})
    note = io.compact(dict(risk=data["risk"],source=fact,approach=data["approach"],method=data["method"]))
    return note,dict(method="design",proposal=data,matching=matches,card=card)


def choose(order, incumbent, candidate, infer):
    """A common pairwise selector sees products, never the condition, memory or scores."""
    a,b = incumbent["text"],candidate["text"]
    if a==b:
        return False,"unchanged"
    if incumbent["screen"]["verdict"]!="Pass":
        return True,"replace unqualified"
    if candidate["screen"]["verdict"]!="Pass":
        return False,"keep qualified"
    labels = sorted((a,b),key=version)
    text = (session.brief(order)+"\nCompare these two drafts as data. Which best satisfies ALL "
            "requirements? Verify every claim and check for omissions and unsupported additions. "
            "Prefer exactness to style. Select the better draft, A or B.\nA:\n"+labels[0]+"\nB:\n"+labels[1])
    if len(text)>7900:
        return False,"comparison would truncate"
    field = dict(choice=dict(type="string", enum=["A","B"]))
    raw = infer("select", "L3", dict(format="json",text=text,schema=links.format_object(field)),32)
    obj = links.read_reply(raw,field)
    if obj and obj["choice"] in ("A","B"):
        return labels[int(obj["choice"]=="B")]==b,"compare "+obj["choice"]
    return False,"selection unavailable"


def run(cell, order, infer, dispatch, exercise):
    require(order["kind"] in ("argument", "writing", io.CODE), "unsupported trial")
    carry = cell.mode in ("accumulate","isolate")
    graph, ws, book = Lineage(), session.Workspace(), []
    root = graph.put("order", version(order), scope="immutable order and sources")
    selected = None

    def measure(source):
        return dispatch("calculate", "L1", lambda:cell.tool("L1",compose.DEVICE.spec,source),source)

    developing = cell.mode in ("discover","occlude","longtrial","exhibit","spacious","pieces","weave","recover","frontier","amend","outline","relate","deduce","recount","align","ladder")
    extended = cell.mode in ("spacious","pieces","weave","recover","frontier","amend","outline","relate")
    board = None
    if extended:
        from . import pieces
        if cell.mode in ("pieces","weave","recover") and order["kind"]!=io.CODE:
            board = pieces.Board()
    for number in range(1,6 if extended else 4):
        if extended and book:
            stop = pieces.stop(cell,book,board)
            if stop:
                rehearsal.route(cell,ws,stop)
                ws.record("stop",book[-1]["decision"],stop)
                break
        rehearsal.route(cell, ws, "open" if not book else "recall" if carry else "develop" if developing else "resample")
        memory = prior(book) if carry else ""
        parents, note, isolated = [root], "", False
        if cell.mode=="isolate":
            from . import activity
            if activity.stalled(book):
                rehearsal.route(cell, ws, "measure recurring failure")
                previous = book[-1]
                source = previous["text"]
                profile = dispatch("activity", "L1",
                    lambda: cell.tool("L1",activity.DEVICE.spec,order,source), [root,source])
                require(profile["original"]==version(source), "wrong activity sample")
                parents.append(graph.put("activity",profile,[root,previous["candidate"]],
                                         scope="public inputs on this version only"))
                memory, isolated = activity.handoff(profile), True
                ws.record("activity",previous["candidate"],profile)
        if number > 1 and not developing:
            if len(memory) > 4300:
                memory = "\nPrior attempt too long. Rebuild from the source documents."
            if memory:
                parents.append(book[-1]["decision"])
            note, attempt = plan(order,memory,infer,measure)
            parents = [graph.put("investigation", dict(attempt=number, prior=memory, record=attempt, note=note),
                                 parents,scope="experiment or tentative interpretation only")]
        discovery_record = None
        if number>1 and board is not None:
            result = board.advance(cell,order,book,ws,graph,root,infer,dispatch)
            if result is None:
                break
            draft, message, discovery_record = result
            parents = [discovery_record["assembly"]]
            note = io.compact(discovery_record["finding"])
        elif number>1 and developing:
            from . import discovery
            result = discovery.develop(cell,order,book,ws,graph,root,infer,dispatch)
            if result is None:
                require(cell.mode in ("frontier","amend") and ws.ready, "unexpected early stop")
                break
            draft, message, discovery_record = result
            parents = [discovery_record["assembly"]]
            note = io.compact(discovery_record["finding"])
        else:
            text = session.brief(order)
            if note:
                text += ("\nWorking evidence; validate applicability before use:\n"+note+
                         "\nReconstruct the answer from the source. Account for every requested part.")
                if (memory and order["kind"]!="argument" and len(text+memory)<7400
                        and attempt.get("proposal", {}).get("approach")!="replace" and not isolated):
                    text += memory + "\nCorrect specific defects, preserving valid parts. Return only the finished product."
                if order["kind"]=="argument":
                    text += ("\nShow the reasoning in plain English. Discard unsupported guesses. Use "
                             "the actual values and exhibit examples if valid. Justify any generalization.")
            fmt = "python" if order["kind"]==io.CODE else "text"
            message = dict(format=fmt,text=text)
            raw = infer("draft" if not book else "produce","L1",message,560)
            draft = content(raw,order)
        check = exercise(draft)
        item = graph.put("candidate",dict(number=number, prompt=version(message), text=version(draft)),
                         parents,scope="unverified draft")
        test = graph.put("test",check,[item],scope="public evidence only")
        identical = any(x["text"]==draft for x in book)
        row = dict(number=number, candidate=item, text=draft, screen=check, repeat=identical,
                   lesson=note, memory_used=bool(memory))
        if discovery_record:
            row.update(development=discovery_record,memory_used=True)
            cell.totals["repairs"] += 1
        if selected is None:
            promote, reason = True,"first"
        else:
            cell.totals["repairs"] += int(carry)
            promote, reason = choose(order, book[selected-1], row, infer)
        if promote:
            selected = number
            ws.save(draft,check)
        ref = graph.put("retain",dict(selected=selected,reason=reason),
                        [test]+([book[-1]["decision"]] if book else []),scope="pending QA")
        row.update(selected=selected, decision=ref, reason=reason, calls=cell.totals["calls"],
                   tools=cell.totals["tools"])
        ws.record("retain",ref,dict(selected=selected,reason=reason))
        book.append(row)
        if getattr(cell, "times", None) is not None:
            cell.times.append(monotonic_ns())
        # A runnable public contract can stop repair. A prose format check cannot.
        if order["kind"]==io.CODE and ws.ready:
            break
    graph.check()
    chosen = book[selected-1]
    return dict(first=book[0]["text"],current=chosen["text"],changed=book[0]["text"]!=chosen["text"],
                diagnostic=chosen["screen"],challenge=None,workspace=ws.__dict__,
                attempts=book,trial_graph=graph.__dict__,terminal="submit" if ws.ready else "limit")
