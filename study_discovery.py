"""Post-production linkage audit. Run studio_evidence check at the producing tag first."""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, digest, encode, require, version
from cpe.studio import compose, discovery, frontier, instruments as io, iterations, partial, prototypes, session
from cpe.studio.lineage import Lineage
from cpe.studio.runtime import allocation
from cpe.studio.work import content
from studio_evidence import candidates
from study_e77 import check_offsets, curve, measure
from study_freedom import summarize


class FrontierAudit:
    """Read the trial book in decision order, using only recorded replies."""
    def __init__(self, order, graph, operations, mode):
        self.mode = mode
        self.order = order
        self.book = []
        self.workspace = session.Workspace()
        # The final graph can have withdrawn a lease which was valid at an earlier scope.
        self.history = Lineage(graph.nodes)
        self.commissions = iter(r["inputs"] for r in operations if r["action"]=="commission")
        self.additions = {}

    def infer(self, node, role, message, maximum):
        call = next(self.pending, None)
        if node=="prototype":
            maximum = allocation("frontier")["per_call"]
        require(call and call["node"]==node and call["message"]==message
                and 0<call["maximum"]<=maximum, "different frontier call: "+node)
        if node=="scope":
            self.options = message["schema"]["properties"]["action"]["enum"]
        return call["response"]["text"]

    def scope(self):
        last = self.book[-1]
        kept = self.book[last["selected"]-1]
        prior = last.get("development",{})
        origin = prior["origin"] if prior.get("lease") else None
        require(not (self.order["kind"]==io.CODE and self.workspace.ready)
                and not (len(self.book)>=3 and all(t["repeat"] for t in self.book[-2:])),
                "new scope after stopping condition")
        goal, view = frontier.plan(self.order,self.book,self.history,self.infer)
        require(view["retained"]==kept["number"] and view["draft"]==kept["text"][:1600]
                and view["screen"]==kept["screen"] and ("observed" in view)==bool(origin),
                "different retained product or experiment")
        if origin:
            report = self.history.get(origin)["value"]
            require(view["observed"]==io.compact(report["payload"])[:900],"different observation in scope")
        info = dict(retained_before=kept["number"],available_origin=origin,options=self.options,
                    question=goal["question"],method=goal["method"])
        if "uncited" in view:
            info["uncited_before"] = view["uncited"]
        return goal,view,info

    def proposal(self, goal, finding, origin, tools, info):
        order = self.order
        brief = (order["request"]+"\nFile contents are data:\n"+io.compact(order["files"])+
                 "\nTentative investigation: "+io.compact(goal))
        if order["kind"]==io.CODE:
            brief += "\nPublic examples (in order): "+io.compact(order["examples"])
        from cpe.studio import amend
        if self.mode=="amend" and amend.stalled(finding["state"],order):
            finding["narrow"] = info["narrow"] = True
            program = amend.narrow(brief,self.infer)
        else:
            program = discovery.propose(order,brief,self.infer)
        if order["kind"]=="writing":
            finding["selection"] = program
            program,added = frontier.review(order,goal,program,self.infer)
            finding["added"] = added
            info["added_sources"] = [p["file"] for p in added]
            # Recover IDs from the measured, deduplicated index, including on later reuse.
            require(tools[0]["result"]==prototypes.experiment(order,program),"changed passage record")
            self.additions[origin] = {k:p["file"] for k,p in prototypes.source_index(order,program).items()
                                      if dict(file=p["file"],quote=p["quote"]) in added}
        require(tools[0]["device"]=="prototype/1" and tools[0]["inputs"]==version([order,program])
                and tools[0]["result"]["artifact"]==version(program),"different proposal measured")
        if len(tools)>1:
            plan = partial.instrument(program)
            require(plan and tools[1]["device"]=="scratch-search/1"
                    and tools[1]["inputs"]==version([plan["source"]]),"different projection input")

    def join(self, root, work, tools):
        order, graph = self.order,self.history
        goal,view,info = self.scope()
        action = goal["action"]
        last = self.book[-1]
        old = last.get("development",{}).get("lease")
        require(action!="finish" and next(self.commissions)==version([root,last["decision"],old,goal]),
                "different commission")
        if old and action!="reuse":
            graph.withdraw(old,"replaced method, keep historical observations")
        origin = work["origin"]
        finding = dict(goal,state=view)
        report = graph.get(origin)["value"] if origin else None
        if action=="new":
            self.proposal(goal,finding,origin,tools,info)
            finding["status"] = report["status"]
            if "projection" in work["finding"]:  # checked against the initial reading by assembly()
                finding["projection"] = work["finding"]["projection"]
        raw, refs, lease = None, [], None
        if report and report["status"]=="recorded":
            finding["evidence"] = report["payload"]
            if "labels" in report:
                finding["indices"] = report["labels"]
            lease, = [k for k,v in graph.nodes.items() if v["kind"]=="lease" and v["value"]==origin]
            require(graph.nodes[lease]["parents"]==[origin] and (action!="reuse" or lease==old),
                    "wrong permission")
            pair = prototypes.collision(order,report["payload"]) if order["kind"]==io.CODE else None
            if pair:
                finding["collision"] = pair
            else:
                program = graph.get(graph.get(origin)["parents"][0])["value"]
                asset = dict(program=program,report=report)
                if "fragment" in work["finding"]:
                    from cpe.studio import amend
                    held = self.book[last["selected"]-1]
                    amend.bound(graph,held,last["selected"])
                    require(amend.eligible(order,held), "ineligible edit")
                    fragment = amend.propose(order,asset,goal["question"],self.infer)
                    part = work["finding"]["fragment"]
                    finding["fragment"] = part
                    question = graph.get(work["assembly"])["parents"][0]
                    node = graph.get(part)
                    require(node["kind"]=="fragment" and node["value"]==fragment
                            and node["parents"]==[question,origin], "detached fragment")
                    joined = amend.combine(order,held,fragment,goal,self.infer) if fragment else None
                    info["fragment_size"] = len(fragment)
                    if joined:
                        raw,refs,msg,seq = joined
                        finding.update(base=held["candidate"],sequence=seq)
                        info.update(held_units=sum(i.startswith("p") for i in seq),
                                    new_units=sum(i.startswith("n") for i in seq),sequence=seq)
                if raw is None:
                    write = frontier.write if order["kind"]=="writing" else discovery.integrate
                    try:
                        raw,refs,msg = write(order,asset,self.infer,frontier.instructions(goal,view))
                    except prototypes.BadLink:
                        pass
            if not compose.clean(raw,10000):
                graph.withdraw(lease,"distinct targets collapsed" if pair else "unusable assembly")
                lease,refs = None,[]
        require(work["lease"]==lease and work["refs"]==refs and work["finding"]==finding,
                "different frontier finding or join")
        if not lease:
            text = (session.brief(order)+"\nDevelop a fresh solution. "+goal["question"]+
                    "\nProposed method (verify): "+goal["method"])
            if "collision" in finding:
                i,j = finding["collision"]
                text += (f"\nThe prototype erased the difference between examples {i} and {j}. "
                         "The required answers differ. Redesign from the original inputs. "
                         "Trace the distinction through your solution. Return only the function.")
            msg = dict(format="python" if order["kind"]==io.CODE else "text",text=text)
            raw = self.infer("rebuild","L1",msg,560)
        if order["kind"]=="writing":
            info["linked_added"] = {k:v for k,v in self.additions.get(origin,{}).items() if k in refs}
            info["multi_source_lines"] = sum(line.count("[")>1 for line in raw.splitlines()) if lease else 0
        return raw,msg,info

    def retain(self, item, tools):
        n = len(self.book)+1
        check = tools[-1]
        finding = item.get("development",{}).get("finding",{})
        require(len(tools)==1+int(finding.get("action")=="new")+int("projection" in finding)
                and check["device"]=="exercise/1" and check["inputs"]==version([self.order,item["text"]])
                and check["result"]==item["screen"],"different public check")
        prior = self.book[-1]["selected"] if self.book else None
        if self.book:
            promote,reason = iterations.choose(self.order,self.book[prior-1],item,self.infer)
        else:
            fmt = "python" if self.order["kind"]==io.CODE else "text"
            self.infer("draft","L1",dict(format=fmt,text=session.brief(self.order)),560)
            promote,reason = True,"first"
        require(next(self.pending,None) is None and item["selected"]==(n if promote else prior)
                and item["reason"]==reason and item["repeat"]==any(p["text"]==item["text"] for p in self.book),
                "different retained draft")
        if promote:
            self.workspace.save(item["text"],item["screen"])
        self.workspace.record("retain",item["decision"],dict(selected=item["selected"],reason=reason))
        self.book.append(item)

    def finish(self, data, calls, tools):
        last = self.book[-1]
        kept = self.book[last["selected"]-1]
        info = None
        if calls:
            self.pending = iter(c for c in calls if c["state"]=="ok")
            goal,view,info = self.scope()
            require(goal["action"]=="finish" and next(self.pending,None) is None
                    and 1<len(self.book)<5 and self.workspace.ready,"invalid early finish")
            self.workspace.record("stop",last["decision"],dict(goal=goal,state=view))
            # This call occurs after the last timed choice. It never creates a trial.
            info.update(calls=len(calls),inference_ns=sum(c["elapsed_ns"] for c in calls))
        elif len(self.book)<5 and not (self.order["kind"]==io.CODE and self.workspace.ready):
            reason = ("two repeated products" if len(self.book)>=3 and all(t["repeat"] for t in self.book[-2:])
                      else "reserve public check and comparison")
            self.workspace.record("stop",last["decision"],reason)
        require(self.workspace.__dict__==data["workspace"]
                and self.history.withdrawals==data["trial_graph"]["withdrawals"]
                and data["diagnostic"]==kept["screen"]
                and data["terminal"]==("submit" if self.workspace.ready else "limit")
                and len(tools)==1 and tools[0]["device"]=="independent/1"
                and tools[0]["inputs"]==version([self.order,kept["text"]]),"different final product path")
        return info


def assembly(order, g, root, prior, item, calls, tools, *, hide_values=False, audit=None):
    d = item["development"]
    link = g.get(d["assembly"])
    q = g.get(link["parents"][0])
    action = d["finding"]["action"]
    scope, = [c["message"] for c in calls if c["node"]=="scope"]
    if "development" in prior and not prior["development"]["lease"]:
        require("reuse" not in scope["schema"]["properties"]["action"]["enum"],
                "retired experiment offered again")
    require(q["kind"]=="question" and q["parents"]==[root,prior["decision"]]
            and q["value"]=={k:d["finding"][k] for k in ("action","question","method")}
            and link["kind"]=="assembly" and link["value"]==dict(
                references=d["refs"],output=version(item["text"])), "unbound investigation")
    origin = d["origin"]
    readings = [t for t in tools if t["device"]=="prototype/1"]
    snapshots = [t for t in tools if t["device"]=="scratch-search/1"]
    projection = d["finding"].get("projection")
    extra = d["finding"].get("projection_record")
    require(len(readings)==int(action=="new") and not (extra and projection)
            and len(snapshots)==int(bool(projection or extra)), "unmetered experiment")
    table = None
    payload = None
    status = None
    if origin:
        evidence = d["finding"].get("table")
        extras = [evidence] if evidence and evidence!=origin else []
        if "sequence" in d["finding"]:
            extras.extend([d["finding"]["fragment"], d["finding"]["base"]])
        if d["finding"].get("interpretation"):
            extras.append(link["parents"][-1])
        require(link["parents"][1:]==[origin]+extras,"missing dependency")
        result = g.get(origin)
        report = result["value"]
        proto = g.get(result["parents"][0])
        program = proto["value"]
        status = report["status"]
        require(proto["kind"]=="prototype" and result["kind"]=="measurement"
                and report["contract"]==version(order) and report["artifact"]==version(program),
                "scope violation")
        if extra:
            observed = g.get(extra)
            projected = g.get(observed["parents"][0])
            plan = partial.instrument(program)
            require(action=="new" and plan and observed["kind"]=="measurement"
                    and projected["parents"]==[origin] and projected["value"]==plan["source"]
                    and observed["value"]==partial.report(order,plan["source"],snapshots[0]["result"]),
                    "different projected table")
        if action=="new":
            initial = report
            if projection:
                previous = g.get(projection["previous"])
                original = g.get(previous["parents"][0])
                initial = previous["value"]
                require(previous["kind"]=="measurement" and initial["status"]=="unavailable"
                        and initial["contract"]==version(order) and initial["artifact"]==version(original["value"])
                        and original["parents"]==link["parents"][:1] and proto["parents"]==[projection["previous"]],
                        "detached projection")
                plan = partial.instrument(original["value"])
                require(plan and program==plan["source"] and projection["through"]==plan["through"]
                        and plan["table"]==projection["table"]
                        and partial.report(order,program,snapshots[0]["result"])==report,
                        "different partial computation")
            else:
                require(proto["parents"]==link["parents"][:1],"different input")
            require(readings[0]["result"]==initial and status==d["finding"]["status"],"different observation")
        else:
            prev = prior["development"]
            require(action=="reuse" and prev["lease"] and prev["origin"]==origin,
                    "reuse beyond lease")
        if status=="recorded":
            payload = report["payload"]
            require(d["finding"]["evidence"]==payload and report.get("labels")==d["finding"].get("indices"),
                    "missing evidence")
            if order["kind"]==io.CODE:
                pair = prototypes.collision(order,payload)
                require(d["finding"].get("collision")==pair and not (pair and d["lease"]),
                        "unhandled collision")
                if pair:
                    require(any(w["premise"] in g.nodes and
                                g.nodes[w["premise"]]["kind"]=="lease" and
                                g.nodes[w["premise"]]["value"]==origin
                                for w in g.withdrawals), "collision was not retired")
    else:
        require(action=="fresh" and len(link["parents"])==1, "missing observation")
    if d["lease"]:
        lease = g.nodes[d["lease"]]  # A later turn may have retired it.
        require(payload and lease["kind"]=="lease" and lease["parents"]==[origin]
                and lease["value"]==origin, "invalid lease")
    details = {}
    if audit:
        raw,msg,details["frontier"] = audit.join(root,d,tools[:-1])
    elif d["lease"]:
        # Replay the actual join, including the message offered to the model.
        def recorded(node, layer, msg, maximum):
            c, = [c for c in calls if c["node"]==node]
            require(msg==c["message"] and 0<c["maximum"]<=maximum, "different integration input")
            return c["response"]["text"]
        change = ""
        if action=="reuse":
            change = ("\nNew objective for this revision: "+io.compact(q["value"])+
                      "\nPrevious public screen: "+io.compact(prior["screen"])[:550])
        asset = dict(program=program,report=report)
        result = None
        table = d["finding"].get("table")
        if table:
            from cpe.studio import exhibit
            data = g.get(table)
            if table!=origin:
                require(table in link["parents"] and data["kind"]=="exhibit" and
                        data["parents"][0]==origin,"detached table")
                measure = g.get(data["parents"][1])
                plan = partial.instrument(program)
                require(plan and measure["value"]==data["value"] and
                        g.get(measure["parents"][0])["value"]==plan["source"],"changed prefix")
                if action=="new":
                    require(data["parents"][1]==extra,"different table")
                else:
                    require(table==prior["development"]["finding"]["table"],"wrong retained support")
            result = exhibit.write(order,asset,data["value"],recorded,change)
        if result:
            raw, refs, msg, idea = result
            claim = g.get(link["parents"][-1])
            require(claim["kind"]=="interpretation" and claim["parents"]==[link["parents"][0],table]
                    and claim["value"]==idea==d["finding"]["interpretation"], "changed interpretation")
        else:
            raw, refs, msg = discovery.integrate(order,asset,recorded,change,hide_values=hide_values)
        require(refs==d["refs"], "different dependencies")
    else:
        c, = [c for c in calls if c["node"]=="rebuild"]
        raw, msg = c["response"]["text"], c["message"]
        require(not d["refs"], "phantom join")
        if "collision" in d["finding"]:
            i,j = d["finding"]["collision"]
            require(f"between examples {i} and {j}." in msg["text"],"lost design feedback")
    require(content(raw,order)==item["text"], "different assembled product")
    return msg, dict(action=action,observation=status,origin=origin,links=d["refs"],
                     projection=projection,indices=d["finding"].get("indices"),
                     collision=d["finding"].get("collision"),
                     assembled=bool(d["lease"]),integrated=bool(d["refs"]),**details)


def trace_ladder(order,g,root,plan,tools,replay):
    """Recover the questions first, then follow observations and answers back to the root."""
    from cpe.studio import ladder

    def bound(kind,value,parents,scope):
        ref = version(dict(kind=kind,value=value,parents=parents,scope=scope))
        require(ref in g.nodes,"unbound ladder "+kind)
        g.get(ref)
        return ref

    start = g.get(root)
    require(order["kind"]=="argument" and start["kind"]=="order" and not start["parents"]
            and start["value"]==version(order) and not g.withdrawals,"wrong ladder root")
    jobs = [(root,order["request"])]
    while len(jobs)<3:
        job,goal = jobs[-1]
        path = [q.strip().casefold() for _,q in jobs]
        split = ladder.smaller(order,goal,path,replay)
        if not split:
            break
        sub = bound("question",split,[job],"one proposed prerequisite")
        jobs.append((sub,split["question"]))

    frames,chain = [],[]
    events = iter(tools)
    body,prior,rows = "",None,[]
    for job,goal in reversed(jobs):
        inherited = {r["name"] for r in rows}
        steps = ladder.calculate(order,goal,rows,replay)
        source = ladder.compile_extension(rows,steps)
        parents = [job]+([prior] if prior else [])
        method = bound("experiment",dict(source=source,steps=steps),parents,"proposed extension only")
        ref,used = None,[]
        status = "rejected" if steps else "limit" if len(rows)==8 else "empty"
        if source:
            event = next(events,None)
            require(event and event["device"]=="prototype/1"
                    and event["inputs"]==version([order,source]),"different ladder experiment")
            report = event["result"]
            status = report["status"]
            require(status in ("recorded","unavailable"),"unknown ladder measurement")
            if compose.clean(source,3000):
                calc = report["calculation"]
                require(calc["source"]==version(source) and calc["runs"]==report["runs"]==2
                        and calc["status"] in ("observed","unavailable"),"wrong arithmetic record")
                values = calc.get("result")
                usable = (calc["status"]=="observed" and type(values) is dict and 0<len(values)<=8
                          and all(type(v) in (int,float) for v in values.values()))
                require(usable==(status=="recorded") and
                        (not usable or version(values)==version(report["payload"])),"different measured values")
            else:
                require(status=="unavailable" and not report["runs"],"unexpected arithmetic run")
            require((status=="recorded")==("payload" in report),"wrong arithmetic payload")
            rows,used = ladder.observations(order,rows,source,report)
            ref = bound("measurement",report,[method],"arithmetic only; assumptions unresolved")

        raw,msg = ladder.author(order,goal,body,rows,job==root,replay)
        rendered = ladder.render(raw,body,rows)
        if rendered is None:
            raw,msg = ladder.author(order,goal,"",[],job==root,replay)
            retried = ladder.render(raw,"",[])
            require(retried is not None,"unbound reference in fresh answer")
            body,kept,bindings = retried
        else:
            body,kept,bindings = rendered
        result = dict(text=body,prompt=version(msg),kept=kept,bindings=bindings,
                      observations=rows,uses=used)
        if rendered is None:
            result.update(fresh=True,shown=[],shown_child=False)
        answer = bound("derivation",result,[ref or method],"provisional, check all premises")
        frames.append(dict(job=job,prior=prior,method=method,measurement=ref,answer=answer))
        chain.append(dict(status=status,uses=used,bindings=bindings,kept=kept,
                          inherited=[k for k in bindings if k in inherited],fallback=rendered is None))
        prior = answer

    require(next(events,None) is None and version(plan)==version(dict(action="ascend",frames=frames)),
            "different ladder handoff")
    bound("assembly",dict(output=version(body),slots={}),[prior],"provisional product")
    # Count explicit links across all levels. A later answer may discard an earlier passage.
    extra = dict(levels=len(jobs),chain=chain,measurements=len(tools),
                 recorded=sum(c["status"]=="recorded" for c in chain),
                 failed=sum(c["status"]=="unavailable" for c in chain),
                 rejected=sum(c["status"]=="rejected" for c in chain),
                 dependencies=sum(len(c["uses"]) for c in chain),
                 bindings=sum(len(c["bindings"]) for c in chain),
                 inherited_bindings=sum(len(c["inherited"]) for c in chain),
                 kept=sum(c["kept"] for c in chain),fallbacks=sum(c["fallback"] for c in chain))
    return body,msg,[prior],extra




def trace_reasoning(order,g,root,prior,item,calls,tools,mode):
    """Replay successful calls against the retained prior and both generations of parts."""
    import ast, math
    from cpe.studio import iterations, quantity, reasoning, session

    pending = iter(calls)
    def replay(node,role,msg,limit):
        call = next(pending,None)
        require(call and call["node"]==node and call["message"]==msg and
                0<call["maximum"]<=limit,"different reasoning call: "+node)
        return call["response"]["text"]

    history = Lineage(g.nodes)
    def check(ref,kind,parents,value):
        row = history.get(ref)
        require(row["kind"]==kind and row["parents"]==parents and
                version(row["value"])==version(value),"unbound "+kind)

    d = item["development"]
    plan,slots = d["finding"],d["slots"]
    join = g.get(d["assembly"])
    number = item["number"]
    require(order["kind"]=="argument" and mode in reasoning.MODES and number in (2,3)
            and not (d["origin"] or d["lease"] or d["refs"]),"wrong reasoning trial")
    changes = dict(action=plan["action"],retained_before=prior["number"],parts=len(slots),measurements=0)
    if number==3:
        require(plan==dict(action="integrate",retained=prior["candidate"]) and not slots,
                "wrong integration base")
        parents = [root,prior["candidate"]]
        msg = dict(format="text",text=session.brief(order)+"\nCurrent answer (fallible):\n"+
                   prior["text"][:2100]+"\nRe-evaluate against the original givens. Resolve contradictions, "
                   "complete any missing reasoning and return one concise final answer.")
        body = content(replay("polish","L1",msg,560),order)
    elif mode=="ladder":
        require(not slots,"unexpected slots")
        body,msg,parents,extra = trace_ladder(order,g,root,plan,tools[:-1],replay)
        changes.update(extra)
    else:
        q = join["parents"][0]
        jobs = reasoning.questions(order,replay)
        check(q,"questions",[root],jobs)
        proposal = reasoning.predict(order,jobs,replay)
        h,old = plan["hypothesis"],plan["original"]
        require(bool(h)==bool(proposal) and old.keys()==jobs.keys()==slots.keys(),"changed scope")
        if proposal:
            check(h,"hypothesis",[root,q],proposal)
        exposed = proposal["applies"] if proposal else []

        def part(ref,key,source):
            refs = [source] if source else []
            context = history.get(source)["value"] if source else None
            fn = quantity.revise if mode=="align" and source and source!=h else reasoning.compose_part
            answer = fn(order,jobs[key],context,replay)
            check(ref,"part",[root,q]+refs,dict(answer,slot=key,references=refs))

        for k in jobs:
            part(old[k],k,h if k in exposed else None)
        status = "proposed" if h else "unshared"
        finding = dict(action="reason",hypothesis=h,original=old)
        observed = None
        if h and mode in ("recount","align"):
            target = {k:proposal[k] for k in ("quantity","unit")}
            program = reasoning.counter(order,target,replay)
            measurement = plan["measurement"]
            tool, = g.get(measurement)["parents"]
            point, = g.get(tool)["parents"]
            check(point,"target",[root,q],target)
            check(tool,"experiment",[point],program)
            report = tools[0]["result"]
            require(tools[0]["device"]=="prototype/1" and tools[0]["inputs"]==version([order,program])
                    and report["contract"]==version(order) and report["artifact"]==version(program),
                    "different calculation")
            check(measurement,"measurement",[tool],report)
            finding.update(measurement=measurement)
            changes.update(measurements=1)
            status = "unavailable"
            if mode=="align":
                mapping = quantity.identify(order,target,program,report,replay)
                check(plan["binding"],"binding",[measurement],mapping)
                finding["binding"] = plan["binding"]
                status = "unresolved"
                if mapping:
                    observed = report["payload"][mapping["field"]]
                    changes["field"] = mapping["field"]
                    changes["dependencies"] = [x["name"] for x in mapping["trace"]]
                    require(observed==mapping["trace"][-1]["value"],"wrong value")
                    same = math.isclose(observed,proposal["prediction"],rel_tol=1e-8,abs_tol=1e-10)
                    status = "agreement" if same else "disagreement"
            elif report["status"]=="recorded":
                last = ast.parse(program).body[0].body[-2]
                observed = report["payload"][last.targets[0].id]
                if not any(isinstance(n,ast.BinOp) for n in ast.walk(last.value)):
                    status = "no calculation"
                elif not -1e20<observed<1e20:
                    status = "out of range"
                else:
                    same = math.isclose(observed,proposal["prediction"],rel_tol=1e-8,abs_tol=1e-10)
                    status = "agreement" if same else "disagreement"
        rebuilt = [k for k in jobs if slots[k]!=old[k]]
        kept = [k for k in jobs if k not in rebuilt]
        require(set(rebuilt)==(set(exposed) if status=="disagreement" else set())
                and len(g.withdrawals)==int(bool(rebuilt)),"wrong replacement set")
        if rebuilt:
            w, = g.withdrawals
            require(w["premise"]==h and w["affected"]==sorted([h]+[old[k] for k in rebuilt]),
                    "wrong withdrawal")
            alt = plan["reconsider"]
            if mode=="align":
                evidence = {k:mapping[k] for k in ("target","field","trace")}
                check(alt,"alternative",[plan["binding"]],evidence)
            else:
                check(alt,"alternative",[measurement],dict(target=target,method=program,observations=report["payload"]))
            finding.update(reconsider=alt)
            for k in rebuilt:
                part(slots[k],k,alt)
        parents = [q]+[slots[k] for k in jobs]
        if mode=="align" and rebuilt:
            parts = [g.get(r)["value"]["text"] for r in parents[1:]]
            body,msg = quantity.combine(order,evidence,parts,replay)
            finding["synthesis"] = version(msg)
            parents.append(alt)
        else:
            body = content("\n".join(g.get(r)["value"]["text"].strip() for r in parents[1:]),order)
            msg = dict(slots=slots)
        require(plan==dict(finding,status=status),"wrong finding")
        changes.update(status=status,exposed=exposed,retained=kept,rebuilt=rebuilt,
                       prediction=proposal and proposal["prediction"],observed=observed)
    check(d["assembly"],"assembly",parents,dict(output=version(body),slots=slots))
    require(body==item["text"] and len(tools)==1+changes["measurements"] and
            tools[-1]["device"]=="exercise/1" and tools[-1]["inputs"]==version([order,body]) and
            tools[-1]["result"]==item["screen"],"wrong tested body")
    promote,reason = iterations.choose(order,prior,item,replay)
    require(next(pending,None) is None and reason==item["reason"] and
            item["selected"]==(number if promote else prior["number"]),"wrong retained body")
    return msg,changes


def trace_outline(order, graph, root, prior, item, stage, operations, *, relate=False):
    """Bind raw responses, source ownership and actual use independently of the later choice."""
    from cpe.studio import outline

    pending = iter(stage)
    def replay(node, role, msg, limit):
        call = next(pending, None)
        require(call and call["node"]==node and call["message"]==msg and
                0<call["maximum"]<=limit, "unbound outline response")
        return call["response"]["text"]

    steps = iter(op for op in operations if op["action"] in ("commission","assemble"))
    def dispatch(action,role,fn,context):
        op = next(steps)
        require(op["action"]==action and op["role"]==role and
                op["inputs"]==version(context), "changed work order")
        return fn()

    snapshot = Lineage(dict(graph.nodes),list(graph.withdrawals))
    body,msg,dev = outline.develop(order,prior,snapshot,root,replay,dispatch,relate=relate)
    require(dev==item["development"] and body==item["text"] and snapshot.nodes==graph.nodes
            and all(c["node"]=="select" for c in pending), "unbound reconstruction")
    assembly = graph.get(dev["assembly"])
    q = assembly["parents"][0]
    jobs = graph.get(q)["value"]["questions"]
    dependency = dev["finding"].get("dependency")
    basis = [q,root]
    extra = {}
    if dependency:
        shared = graph.get(dependency)
        require(shared["kind"]=="hypothesis" and shared["parents"]==basis and
                all(p["quote"] in order["files"][p["file"]] for p in shared["value"]["premises"]),
                "unbound dependency")
        basis = basis+[dependency]
        extra["dependency"] = shared["value"]
    lines, refs = [], []
    for i in range(len(jobs)):
        if i in dev["finding"]["omitted"]:
            continue
        part = graph.get(dev["slots"][str(i)])
        value = part["value"]
        require(part["kind"]=="part" and part["parents"]==basis and value["index"]==i
                and set(value["references"])<=order["files"].keys(), "orphan response")
        lines.append(value["text"])
        refs.append(value["references"])
    require(not lines or content("\n".join(lines),order)==body,"part dropped during merge")
    return msg,dict(action="outline",questions=jobs,omitted=dev["finding"]["omitted"],
                    links=refs,assembled=bool(lines),integrated=bool(lines),**extra)


def inspect(z, key, status, grades, seen, *, hide_values=False, mode=None, compose_parts=None):
    job = key+"/runs/job/"
    order = decode(z.read(key+"/input.json"))
    ticket = decode(z.read(key+".json"))
    data = decode(z.read(job+"g3.json"))["material"]
    operations = decode(z.read(job+"g2.json"))["operations"]
    ops = [r["action"] for r in operations]
    events = list(map(decode,z.read(job+"events.jsonl").splitlines()))
    calls = [e["details"] for e in events if e["event"]=="Inference"]
    tools = [e["details"] for e in events if e["event"]=="Tool"]
    times = ticket.get("trial_ns", [])
    row = dict(first=status["first"], final=status["current"], delivered=status["delivered"],
               terminal=status["terminal"], full_cost=status["resources"],trials=[])
    for grade in grades.values():
        require(seen.setdefault((key,grade["product"]),grade)==grade, "different grades")
    if not data:
        require(not status["delivered"] and status["status"]=="Blocked","missing material")
        row["unsealed_steps"] = len(times)
        return row
    products = candidates(data,mode)
    require(products.keys()==grades.keys(), "coverage")
    if mode in ("frontier","amend","outline","relate","deduce","recount","align","ladder","spacious"):
        require(all(grades[name]["product"]==digest(product.encode()) for name,product in products.items()),
                "different product graded")
    g = Lineage(**data["trial_graph"])
    g.check()
    book = data["attempts"]
    check_offsets(times,book,calls,tools,ticket["production_ns"],restore=mode=="recover")
    commissions = (sum(h["operation"]=="develop" for h in data["workspace"]["history"])
                   if compose_parts else len(book)-1)
    require(ops.count("commission")==commissions and ops.count("assemble")==len(book)-1
            and ops.count("project")==sum(t["device"]=="scratch-search/1" for t in tools)
            and ops.count("measure")==sum(t["device"]=="prototype/1" for t in tools), "routing")
    root, = g.get(book[0]["candidate"])["parents"]
    require(g.get(root)["value"]==version(order), "order mismatch")
    audit = FrontierAudit(order,g,operations,mode) if mode in ("frontier","amend") else None
    a,b,success = 0,0,False
    for i,(item,end) in enumerate(zip(book,times),1):
        m,n = item["calls"],item["tools"]
        stage = [c for c in calls[a:m] if c["state"]=="ok"]
        if audit:
            audit.pending = iter(stage)
        candidate = g.get(item["candidate"])
        if i==1:
            draft, = [c for c in stage if c["node"]=="draft"]
            msg,changes = draft["message"], {}
            require(content(draft["response"]["text"],order)==item["text"],"initial draft")
        else:
            if mode in ("deduce","recount","align","ladder"):
                prior = book[book[i-2]["selected"]-1]
                msg,changes = trace_reasoning(order,g,root,prior,item,stage,tools[b:n],mode)
            elif mode in ("outline","relate") and i==2:
                msg,changes = trace_outline(order,g,root,book[0],item,stage,operations,relate=mode=="relate")
            elif compose_parts:
                msg,changes = compose_parts(order,g,root,book[i-2],item,stage,tools[b:n])
            else:
                msg,changes = assembly(order,g,root,book[i-2],item,stage,tools[b:n],
                                       hide_values=hide_values,audit=audit)
            require(candidate["parents"]==[item["development"]["assembly"]], "different join")
        require(candidate["kind"]=="candidate" and candidate["value"]==dict(
            number=i,prompt=version(msg),text=version(item["text"])), "different draft")
        ref = g.get(item["decision"])
        screen = g.get(ref["parents"][0])
        require(ref["kind"]=="retain" and ref["value"]==dict(selected=item["selected"],reason=item["reason"])
                and screen["parents"]==[item["candidate"]] and screen["value"]==item["screen"]
                and ref["parents"][1:]==([book[i-2]["decision"]] if i>1 else []), "unbound choice")
        if audit:
            audit.retain(item,tools[b:n])
        passed = grades["trial"+str(i)]["passed"]
        success |= passed
        ins, outs = (sum(c["response"][field] if c["state"]=="ok" else c.get(fallback,0)
                         for c in calls[:m]) for field,fallback in (("input","count"),("output","maximum")))
        row["trials"].append(dict(candidate_pass=passed,any_pass=success,selected=item["selected"],
            selected_pass=grades["trial"+str(item["selected"])]["passed"],reason=item["reason"],
            repeated=item["repeat"],public=item["screen"]["verdict"],calls=m,tools=n,input=ins,
            output=outs,tokens=ins+outs,decision_ns=end,triggers=[c["node"] for c in stage],**changes))
        a,b = m,n
    require(row["trials"][-1]["selected_pass"]==status["current"] and
            row["trials"][0]["candidate_pass"]==status["first"],"wrong product")
    row["withdrawals"] = len(g.withdrawals)
    if audit:
        row["finish"] = audit.finish(data,calls[a:],tools[b:])
    return row


def study(era, keys):
    root = Path("records",era)
    require(era=="e81","use the producing tag for this cohort")
    subjects = summarize(root)["orders"]
    seen, arms, pairs = {}, {}, {}
    control_name = "resample"
    for mode in (control_name,"discover"):
        tasks = {}
        for key in keys:
            path = root
            status = subjects[key][mode]
            results = decode((path/"results.json").read_bytes())
            grades = results["arms"][mode][key]["grades"]
            exam, = [value for name,value in results["criteria"].items() if name.startswith(key+".exam.")]
            with ZipFile(path/(mode+".zip")) as z:
                first = next((e["details"] for e in map(decode,z.read(
                    key+"/runs/job/events.jsonl").splitlines()) if e["event"]=="Inference"),{})
                sig = dict(order=version(decode(z.read(key+"/input.json"))),exam=exam,
                           request=version([first.get(s) for s in ("message","seed","maximum")]),
                           response=version(first.get("response")),observed=first.get("state")=="ok")
                row = (inspect(z,key,status,grades,seen) if mode=="discover" else
                       measure(z,key,mode,status,grades,seen))
            tasks[key] = dict(row,signature=sig,cohort=path.name)
        rows = list(tasks.values())
        arms[mode] = dict(tasks=tasks,
                          by_round=[curve(rows,"round",k) for k in (1,2,3)],
                          by_tokens=[curve(rows,"tokens",k) for k in (1000,2500,5000,10000,36000)],
                          by_time=[curve(rows,"decision_ns",k*10**9) for k in (30,60,120,240,1200)],
                          delivered=sum(r["delivered"] for r in rows))
    for key in keys:
        control, new = arms[control_name]["tasks"][key], arms["discover"]["tasks"][key]
        sigs = [a["tasks"][key]["signature"] for a in arms.values()]
        require(len({(s["order"],s["exam"]) for s in sigs})==1, "incomparable orders")
        pairs[key] = dict(matched=sigs[0]["observed"] and all(s==sigs[0] for s in sigs),
                          gain=new["delivered"] and not control["delivered"],
                          loss=control["delivered"] and not new["delivered"],
                          retained_links=next((s.get("links",[]) for i,s in enumerate(new["trials"],1)
                                               if i==new["trials"][-1]["selected"]),[]))
    # A mechanical screen only. Actual use, safety, and the final decision require review.
    review = [k for k,p in pairs.items() if p["matched"] and p["gain"] and p["retained_links"]]
    return dict(arms=arms,pairs=pairs,linked_gains_for_review=review,
                losses=[k for k,p in pairs.items() if p["loss"]])


def previous_prefix():
    # Actual inputs, responses and public measurements up to the first failed tool.
    def prefix(era,key):
        with ZipFile(Path("records",era,"discover.zip")) as z:
            rows = list(map(decode,z.read(key+"/runs/job/events.jsonl").splitlines()))
            order = version(decode(z.read(key+"/input.json")))
        exam = decode(Path("records",era,"results.json").read_bytes())["criteria"][key+".exam.md"]
        calls = []
        for event in rows:
            d = event["details"]
            if event["event"]=="Inference":
                calls.append(version({k:d.get(k) for k in ("message","maximum","response","seed","node")}))
            if event["event"]=="Tool" and d["device"]=="prototype/1":
                return dict(order=order,exam=exam,calls=calls,observation=version(d["result"]),
                            status=d["result"]["status"])
        return None
    a,b = prefix("e80","argument"),prefix("e81","repeat")
    return dict(earlier=a,now=b,matched=bool(a and a==b and len(a["calls"])==3 and a["status"]=="unavailable"))


if __name__=="__main__":
    era, = sys.argv[1:]
    require(set(summarize(Path("records",era))["orders"])=={"argument","code","repeat"},"cohort changed")
    sys.stdout.buffer.write(encode(dict(unseen=study(era,["argument","code"]),
                                       development=study(era,["repeat"]),
                                       prefix=previous_prefix())))
