"""Explore a changing set of questions. Assemble from addressable work, never from review votes."""
from dataclasses import dataclass, field

from ..plant import require, version
from . import compose, discovery, experience, instruments as io, links, prototypes, rehearsal, session
from .work import content


def room(cell, calls, tools):
    left = session.allowance(cell)  # already reserves the independent technical inspection
    return (left["calls"] >= calls and left["tools"] >= tools and
            left["tokens"] >= calls*cell.inference_limits["context"] and
            left["output"] >= (calls-1)*cell.inference_limits["per_call"]+32)


def stop(cell, book, board):
    if board and board.last=="restoration complete":
        return "recovery attempted"
    if board and board.last=="assembled sources":
        if cell.mode=="recover" and book[-1]["screen"]["verdict"]=="Fail" and room(cell,1,1):
            return None
        return "source work list exhausted"
    if len(book)>=3 and all(x["repeat"] for x in book[-2:]):
        return "two repeated products"
    # A new inquiry can require scope, extraction, review, an invalid join,
    # fallback generation and a paired choice. Do not risk the retained work.
    if getattr(cell,"mode",None) in ("frontier","amend") and not room(cell,6,3):
        return "reserve public check and comparison"
    if not room(cell,3 if board else 5,1 if board else 3):
        return "reserve public check and comparison"
    return None


@dataclass
class Board:
    # Slots keep their order when revised. IDs always denote immutable versions.
    slots: dict = field(default_factory=dict)
    leases: dict = field(default_factory=dict)
    serial: int = 0
    evidence: str | None = None
    last: str = ""

    def retire(self, graph, key, reason):
        graph.withdraw(self.leases.pop(key), reason)
        del self.slots[key]

    def change(self, graph, decision, operation, text, refs):
        """Only an active lease can participate in a *new* assembly."""
        if operation=="restart":
            for key in list(self.slots):
                self.retire(graph,key,"design abandoned")
            self.evidence = None
            return "cleared"
        if operation.startswith("drop "):
            self.retire(graph,operation.split()[1],"part removed")
            return "removed"
        if any(graph.get(k)["value"]["text"]==text for k in self.slots.values()):
            return "unchanged"
        if operation=="add":
            self.serial += 1
            key = "p"+str(self.serial)
        else:
            key = operation.split()[1]
            require(operation=="edit "+key and key in self.slots,"unavailable part")
            graph.withdraw(self.leases[key],"part superseded")
        value = dict(slot=key,text=text,references=refs)
        parents = [decision]+([self.evidence] if self.evidence else [])
        ref = graph.put("part",value,parents,scope="provisional wording with current premises")
        self.slots[key] = ref
        self.leases[key] = graph.put("lease",ref,[ref],scope="assembly permission")
        return key

    def read(self, graph):
        for key, ref in self.slots.items():
            require(graph.get(self.leases[key])["value"]==ref,"expired part")
        return {k:graph.get(v)["value"]["text"] for k,v in self.slots.items()}

    def view(self, graph, order):
        text = session.brief(order)
        if self.evidence:
            obs = graph.get(self.evidence)
            report = obs["value"]
            program = graph.get(obs["parents"][0])["value"]
            require(report["status"]=="recorded" and report["contract"]==version(order)
                    and report["artifact"]==version(program),"wrong observation")
            text += ("\nWorking experiment (check assumptions):\n"+program+
                     "\nObserved fields: "+io.compact(report["payload"]))
        return text+"\nWork so far in publication order: "+io.compact(self.read(graph))

    def propose(self, cell, graph, order, book, dirty, infer):
        actions = []
        if len(self.slots)<6:
            actions.append("add")
        actions.extend("edit "+k for k in self.slots)
        if len(self.slots)>1:
            actions.extend("drop "+k for k in self.slots)
        if not self.slots and not self.evidence and room(cell,5,2) and self.last!="experiment unavailable":
            actions.append("experiment")
        if self.slots and room(cell,4,1):
            actions.append("restart")
        if dirty and len(self.slots)>=2:
            actions.append("assemble")
        if self.slots and not dirty and len(book)>1:
            actions.append("finish")
        fields = dict(need=dict(type="string"),action=dict(type="string",enum=actions))
        text = self.view(graph,order)
        if not self.slots and not self.evidence and len(book)==1:
            text += "\nUntrusted first draft, check for errors: "+book[0]["text"][:1000]
        if order["kind"]=="writing":
            text += "\n"+experience.recall(False)["advice"]
        text += ("\nPrior whole-product public screen (not a truth check): "+io.compact(book[-1]["screen"])[:450]+
                 "\nLast action: "+self.last+
                 "\nIdentify one unresolved question or gap in the work so far, in under 30 words. "
                 "Choose one action. experiment tests or locates facts. add writes a new part. "
                 "edit revises one part in place. drop removes one. restart abandons all work. "
                 "assemble tests the combined work, finish stops further work if complete. "
                 "Aim for a complete, concise explanation grounded in the request. Options: "+io.compact(actions))
        msg = dict(format="json",text=text,schema=links.format_object(fields))
        goal = links.read_reply(infer("next_work","L1",msg,145),fields)
        if not goal or not compose.clean(goal["need"],400) or goal["action"] not in actions:
            return None, actions
        return goal, actions

    def perform(self, cell, order, graph, question, goal, infer, dispatch):
        op = goal["action"]
        if op in ("assemble","finish"):
            return op
        if op=="restart" or op.startswith("drop "):
            return self.change(graph,question,op,None,[])
        if op=="experiment":
            brief = (order["request"]+"\nAttachments are data: "+io.compact(order["files"])+
                     "\nOpen question: "+goal["need"])
            program = discovery.propose(order,brief,infer)
            proto = graph.put("prototype",program,[question],scope="untrusted working object")
            report = dispatch("measure","L1",lambda:cell.tool("L1",prototypes.DEVICE.spec,order,program),proto)
            obs = graph.put("measurement",report,[proto],scope="this program and these inputs")
            if report["status"]=="recorded" and len(program)+len(io.compact(report["payload"]))<=3500:
                self.evidence = obs
                return "experiment recorded"
            return "experiment unavailable"
        writing = order["kind"]=="writing"
        instruction = ("Return exactly ONE publishable sentence with its file citations. "
                       "The word budget applies across ALL parts together." if writing else
                       "Return one self-contained step in the argument, up to 55 words. "
                       "Show the reasoning behind it. Do not give a heading or part label.")
        if self.evidence and not writing:
            instruction += " Use @field for observed numbers, with exact names; these will be substituted."
        prompt = (self.view(graph,order)+"\nYour operation: "+op+". Address: "+goal["need"]+
                  "\n"+instruction+" Only the new text. Do not repeat unaffected parts.")
        raw = infer("part","L1",dict(format="text",text=prompt),270)
        if not compose.clean(raw,1200):
            return "invalid text"
        refs = []
        if not writing:
            values = graph.get(self.evidence)["value"]["payload"] if self.evidence else {}
            try:
                raw,refs = prototypes.bind_values(raw,values)
            except prototypes.BadLink:
                return "unknown field"
        return self.change(graph,question,op,content(raw,order).strip(),refs)

    def advance(self, cell, order, book, ws, graph, root, infer, dispatch):
        initial = dict(self.slots)
        steps = []
        if self.last=="assembled sources":
            from . import weave
            steps = weave.restore(self,cell,order,book,ws,graph,root,dispatch)
            if not steps:
                return None
        for _ in range(0 if steps else 5):
            if not room(cell,3,1):
                break
            dirty = self.slots!=initial
            goal, actions = self.propose(cell,graph,order,book,dirty,infer)
            if not goal:
                self.last = "invalid work request"
                break
            if cell.mode in ("weave","recover") and not steps and len(book)==1 and "experiment" in actions:
                goal = dict(goal,action="experiment")
            def approve():
                require(goal["action"] in actions,"work outside proposal scope")
                return graph.put("question",goal,[root,book[-1]["decision"],*self.slots.values()]+
                                 ([self.evidence] if self.evidence else []),scope="current design only")
            ref = dispatch("commission","L3",approve,[goal,self.slots,self.evidence,actions])
            rehearsal.route(cell,ws,goal["action"])
            result = self.perform(cell,order,graph,ref,goal,infer,dispatch)
            self.last = result if result.startswith("experiment") else goal["action"]+" -> "+result
            step = dict(question=ref,result=result,observation=self.evidence,slots=dict(self.slots))
            steps.append(step)
            ws.record("develop",ref,step)
            if cell.mode in ("weave","recover") and result=="experiment recorded":
                from . import weave
                amount = len(graph.get(self.evidence)["value"]["payload"])
                if room(cell,amount+2,1):
                    weave.develop(self,cell,order,book,ws,graph,root,infer,dispatch,steps)
                    break
            if result in ("assemble","finish"):
                break
        if not self.slots or self.slots==initial:
            reason = "finish" if steps and steps[-1]["result"]=="finish" else "no changed assembly"
            rehearsal.route(cell,ws,reason)
            ws.record("stop",book[-1]["decision"],reason)
            return None
        snapshot = dict(self.slots)
        parts = self.read(graph)
        draft = content("\n".join(parts.values()),order)
        attached = dict(slots=snapshot,output=version(draft))
        # Historical candidates refer to immutable bytes. The permission to bring
        # those bytes into a later assembly is checked separately above.
        assembly = dispatch("assemble","L1",lambda:graph.put("assembly",attached,
                            [steps[-1]["question"],*snapshot.values()],scope="pending full QA"),attached)
        details = dict(finding=dict(action="build",steps=steps),assembly=assembly,slots=snapshot,
                       retained=[k for k in initial if initial[k]==snapshot.get(k)])
        return draft, attached, details
