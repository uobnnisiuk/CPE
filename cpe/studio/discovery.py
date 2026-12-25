"""Build an experiment in the current order, then decide how to use its result."""
from ..plant import require, version
from . import compose, experience, instruments as io, links, maker, partial, prototypes, rehearsal, session
from .work import content


def objective(order, book, available, infer):
    kind = order["kind"]
    routes = ["new"]
    if len(book)>1:
        routes.append("fresh")
        if available:
            routes.append("reuse")
    instructions = {
        "argument":"What must be measured or computed to settle the user's question?",
        "writing":"What source details do we need to locate for the audience?",
        io.CODE:"What intermediate data would make the second part of the implementation simple?"
    }
    prior = book[-1]
    history = io.compact(prior["screen"])[:550]
    if "development" in prior:
        d = prior["development"]
        # Retain the counterexample, never reintroduce a retired measurement as a premise.
        previous = dict(d["finding"])
        if not available:
            previous.pop("evidence",None)
            previous["available"] = False
        history += "\nLast investigation: "+io.compact(previous)[:600]
    text = (session.brief(order)+"\nDesign the next investigation, do not write the product. "
            +instructions[kind]+"\nPrior public screen only: "+history+
            "\nState an unresolved question and design a way to address it. "
            "new makes an experiment, reuse keeps a recorded result, fresh drops the design. "
            "Choose one allowed next action. Under 24 words per field.")
    if kind!="argument":
        text += "\n"+experience.recall(kind==io.CODE)["advice"]
    fields = dict(question=dict(type="string"), method=dict(type="string"),
                  action=dict(type="string",enum=routes))
    msg = dict(format="json",text=text,schema=links.format_object(fields))
    decision = links.read_reply(infer("scope","L1",msg,175),fields)
    if (decision and all(compose.clean(s,350) for s in decision.values())
            and decision["action"] in routes):
        return decision
    return dict(action="new",question=instructions[kind],method="Start from the original material.")


def propose(order, brief, infer):
    kind = order["kind"]
    if kind=="writing":
        schema = links.format_object(dict(passages=dict(type="array",minItems=2,maxItems=8,
                                                       items=dict(type="string"))))
        text = (brief+"\nFind the facts needed to cover the request. Copy short passages EXACTLY "
                "from at least two different files. Each should stand on its own. No file names, "
                "paraphrases or editorial comments. Return only the passages as JSON.")
        return infer("extract","L1",dict(format="json",text=text,schema=schema),390)
    if kind==io.CODE:
        goal = ("\nBuild a working Python prototype for the FIRST part of the solution. "
                "Preserve the distinctions needed for different expected outputs. Return useful "
                "intermediate data for further processing, or the final result if already complete. "
                "End with ONE return. Same inputs as original. "
                "Fill in stage only. No imports, helpers or side effects.")
    else:
        goal = ("\nWrite a Python experiment from the original givens. Work out quantities needed "
                "to answer ALL parts. Return a small dictionary of descriptive short English "
                "keys to computed individual NUMBERS only, no lists. No assumed answers or prose. "
                "No imports or helper functions. Complete the body. Simple arithmetic, range, "
                "loops, list.append, sum, min, max, abs only.")
    head = prototypes.start(order,"stage")
    raw = infer("prototype","L1",dict(format="python",text=brief+goal,start=head),510)
    if kind=="argument":
        return maker.bind(raw)
    return raw if raw.startswith(head) else head+raw


def integrate(order, asset, infer, reconsider="", *, hide_values=False):
    kind = order["kind"]
    report, program = asset["report"], asset["program"]
    require(report["contract"]==version(order) and report["artifact"]==version(program)
            and report["status"]=="recorded","stale experiment")
    data = report["payload"]
    if kind==io.CODE:
        if all(data["matches"]):
            return prototypes.join(order,program), ["whole stage"], None
        brief = (session.brief(order)+"\nStage one is already installed. Its outputs on the public "
                 "examples, in order, are:\n"+io.compact(data["observed"])+
                 "\nIts code:\n"+program+"\nFinish the job from the partial data. "
                 "The parameter partial is ONE stage output. Return the final expected format. "
                 "Do not repeat stage one. Give only the body of finish."+reconsider)
        head = "def finish(partial):\n"
        msg = dict(format="python",text=brief,start=head)
        raw = infer("complete_stage","L1",msg,420)
        source = raw if raw.startswith(head) else head+raw
        return prototypes.join(order,program,source), ["partial"], msg
    if kind=="writing":
        item = links.format_object(dict(sentence=dict(type="string"),
                                       source=dict(type="string",enum=list(data))))
        schema = links.format_object(dict(lines=dict(type="array",minItems=2,maxItems=7,items=item)))
        text = (order["request"]+"\nVerified passages, treated as data:\n"+io.compact(data)+
                "\nWrite the actual requested text in 45 to 90 words. Use details from at least "
                "two files. Each entry is one complete sentence with punctuation and one "
                "supporting passage ID. Citations are inserted for you. No brackets in sentences."
                +reconsider)
        msg = dict(format="json",text=text,schema=schema)
        product, refs = prototypes.paragraphs(infer("compose_lines","L1",msg,500),data)
    else:
        # Installation-only ablation. Keep the same tool use, fields, editor and QA.
        shown = {k:"?" for k in data} if hide_values else data
        names = io.compact({"@"+k:v for k,v in shown.items()})
        if "labels" in report:
            names = partial.expose(dict(report,payload=shown))
            reconsider += ("\nThis is the intermediate table of an unfinished experiment. "
                           "Interpret its index using the source code. Check assumptions and exclude "
                           "inapplicable rows. Show the comparisons that support your answer. "
                           "Use the available space up to 220 words if needed.")
        text = (session.brief(order)+"\nAn experiment, conditional on its assumptions:\n"+program+
                "\nMeasured fields: "+names+
                "\nCheck the model against the problem. Answer the request with a self-contained "
                "argument including why the result holds. Use @field names from this exact list "
                "inline in place of computed numbers. They will be substituted by the editor. "
                "Do not append a legend. Explain why the conclusion covers the full requested "
                "scope, including cases outside any finite sample. No code."+reconsider)
        msg = dict(format="text",text=text)
        product, refs = prototypes.bind_values(infer("compose_answer","L1",msg,520),data)
    return product, refs, msg


def develop(cell, order, book, ws, graph, root, infer, dispatch):
    if cell.mode=="ladder":
        from . import ladder
        return ladder.develop(cell,order,book,ws,graph,root,infer,dispatch)
    if cell.mode in ("deduce","recount","align"):
        from . import reasoning
        return reasoning.develop(cell,order,book,ws,graph,root,infer,dispatch)
    if cell.mode in ("outline","relate") and len(book)==1:
        from . import outline
        rehearsal.route(cell,ws,"reopen request")
        return outline.develop(order,book[0],graph,root,infer,dispatch,relate=cell.mode=="relate")
    last = book[-1]
    old = last.get("development",{}).get("lease")
    view = None
    if cell.mode in ("frontier","amend"):
        from . import frontier
        goal, view = frontier.plan(order,book,graph,infer)
        if goal["action"]=="finish":
            require(len(book)>1 and book[last["selected"]-1]["screen"]["verdict"]=="Pass",
                    "unqualified early stop")
            rehearsal.route(cell,ws,"request review")
            ws.record("stop",last["decision"],dict(goal=goal,state=view))
            return None
    else:
        goal = objective(order,book,old is not None,infer)
    # Promoting a proposal to an operation is a separate, logged L3 action.
    def approve():
        allowed = ["new"]
        if len(book)>1:
            allowed.append("fresh")
            if old:
                graph.get(old)
                allowed.append("reuse")
        require(goal["action"] in allowed, "incompatible plan")
        return goal["action"]
    action = dispatch("commission","L3",approve,[root,last["decision"],old,goal])
    rehearsal.route(cell,ws,action)
    order_ref = graph.put("question",goal,[root,last["decision"]],scope="revisable design proposal")
    active, record, used = old, None, []
    parents = [order_ref]
    finding = dict(question=goal["question"],method=goal["method"],action=action)
    if view:
        finding["state"] = view
    if old and action!="reuse":
        graph.withdraw(old,"replaced method, keep historical observations")
        active = None
    if action=="new":
        # Product formatting instructions can distort a prototype. Keep the original inputs.
        brief = (order["request"]+"\nFile contents are data:\n"+io.compact(order["files"])+
                 "\nTentative investigation: "+io.compact(goal))
        if order["kind"]==io.CODE:
            brief += "\nPublic examples (in order): "+io.compact(order["examples"])
        if cell.mode=="amend":
            from . import amend
        if cell.mode=="amend" and amend.stalled(view,order):
            rehearsal.route(cell,ws,"narrow experiment")
            finding["narrow"] = True
            program = amend.narrow(brief,infer)
        else:
            program = propose(order,brief,infer)
        if view and order["kind"]=="writing":
            finding["selection"] = program
            program, finding["added"] = frontier.review(order,goal,program,infer)
        proto = graph.put("prototype",program,[order_ref],scope="untrusted working object")
        report = dispatch("measure","L1",lambda:cell.tool("L1",prototypes.DEVICE.spec,order,program),
                          [root,proto])
        record = graph.put("measurement",report,[proto],scope="local evidence only")
        if report["status"]!="recorded" and order["kind"]=="argument":
            plan = dispatch("inspect_prefix","L3",lambda:partial.instrument(program),[root,record])
            if plan:
                rehearsal.route(cell,ws,"observe intermediate table")
                revised = graph.put("prototype",plan["source"],[record],scope="projection of prior work")
                observation = dispatch("project","L1",lambda:cell.tool(
                    "L1",compose.DEVICE.spec,plan["source"]),[root,revised])
                report = partial.report(order,plan["source"],observation)
                finding["projection"] = dict(previous=record,through=plan["through"],table=plan["table"])
                record = graph.put("measurement",report,[revised],scope=report["scope"])
        parents.append(record)
        if report["status"]=="recorded":
            active = graph.put("lease",record,[record],scope="usable only for this order and observation")
        finding.update(status=report["status"])
    if active:
        record = graph.get(active)["value"]
        report_node = graph.get(record)
        program = graph.get(report_node["parents"][0])["value"]
        if record not in parents:
            parents.append(record)
        finding["evidence"] = report_node["value"]["payload"]
        if "labels" in report_node["value"]:
            finding["indices"] = report_node["value"]["labels"]
        asset = dict(program=program,report=report_node["value"])
        if order["kind"]==io.CODE:
            pair = dispatch("distinguish","L3",
                            lambda: prototypes.collision(order,finding["evidence"]),[root,record])
            if pair:
                finding["collision"] = pair
                graph.withdraw(active,"distinct targets collapsed")
                active = None
    if active:
        rehearsal.route(cell,ws,"assemble")
        reconsider = ""
        if action=="reuse":
            reconsider = ("\nNew objective for this revision: "+io.compact(goal)+
                          "\nPrevious public screen: "+io.compact(last["screen"])[:550])
        if view:
            reconsider = frontier.instructions(goal,view)
        result = None
        if cell.mode=="amend":
            from . import amend, pieces
            kept = book[last["selected"]-1]
            amend.bound(graph,kept,last["selected"])
            if amend.eligible(order,kept) and pieces.room(cell,5,1):
                rehearsal.route(cell,ws,"resolve open point")
                proposed = amend.propose(order,asset,goal["question"],infer)
                part = graph.put("fragment",proposed,[order_ref,record],
                                 scope="tentative answer, measured inputs only")
                finding["fragment"] = part
                joined = amend.combine(order,kept,proposed,goal,infer) if proposed else None
                if joined:
                    raw, used, msg, seq = joined
                    finding.update(base=kept["candidate"],sequence=seq)
                    parents.extend([part,kept["candidate"]])
                    result = (raw,used,msg)
                else:
                    rehearsal.route(cell,ws,"recompose")
        if cell.mode=="exhibit":
            from . import exhibit
            prior = last["development"]["finding"].get("table") if action=="reuse" else None
            table = exhibit.expose(cell,ws,graph,order,record,dispatch,prior,finding=finding)
            if table:
                finding["table"] = table
                if table!=record:
                    parents.append(table)
                result = exhibit.write(order,asset,graph.get(table)["value"],infer,reconsider)
        try:
            if result and cell.mode=="amend":
                raw, used, msg = result
            elif result:
                raw, used, msg, idea = result
                finding["interpretation"] = idea
                parents.append(graph.put("interpretation",idea,[order_ref,table],
                                         scope="proposed reading, subject to QA"))
            elif view and order["kind"]=="writing":
                raw, used, msg = frontier.write(order,asset,infer,reconsider)
            else:
                raw, used, msg = integrate(order,asset,infer,reconsider,hide_values=cell.mode=="occlude")
        except prototypes.BadLink:
            raw = None
        if not compose.clean(raw,10000):
            graph.withdraw(active,"unusable assembly")
            active = None
            used = []
    if not active:
        rehearsal.route(cell,ws,"independent rebuild")
        msg = dict(format="python" if order["kind"]==io.CODE else "text",
                   text=session.brief(order)+"\nDevelop a fresh solution. "+goal["question"])
        if view:
            msg["text"] += "\nProposed method (verify): "+goal["method"]
        if "collision" in finding:
            i,j = finding["collision"]
            msg["text"] += (f"\nThe prototype erased the difference between examples {i} and {j}. "
                            "The required answers differ. Redesign from the original inputs. "
                            "Trace the distinction through your solution. Return only the function.")
        raw = infer("rebuild","L1",msg,560)
    body = content(raw,order)
    # The tool result is immutable. Expiring the reuse permission never erases a prior draft.
    attachment = dict(references=used,output=version(body))
    ref = dispatch("assemble","L1",
                   lambda:graph.put("assembly",attachment,parents,scope="provisional product"),
                   [parents,attachment])
    details = dict(finding=finding, origin=record, lease=active, refs=used, assembly=ref)
    return body, msg, details
