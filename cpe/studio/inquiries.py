"""Temporary, serial investigations. A catalogue is control data, not a verdict."""
from ..plant import Halt, version
from . import instruments as io, relay, revision
from .work import content


class Inquiries:
    def __init__(self):
        self.turns = {}
        self.latest = {}

    def menu(self, choices, left):
        choices += ["detail:"+name for name in self.turns]
        if left["calls"]>=4 and left["tools"]>=1 and left["tokens"]>=25000 and left["output"]>=3000:
            choices += ["investigate", *("follow:"+name for name in self.turns)]
        return ("\nYou can investigate a specific uncertainty in an independent context "
                "with an executable experiment. Choose investigate for a new question or "
                "follow:bN to continue a prior one. Put the question in instruction. "
                "Ask for detail:bN to see the last experiment. Review the answer yourself. "
                "Only investigate if useful. Allow two calls for revision. "
                "Your investigations so far (charged to this order): "+io.compact(self.latest))

    def detail(self, name):
        return io.compact(self.turns[name][-1])

    def conduct(self, name, question, cell, order, infer, measure, put, experiment_prompt):
        if not name:
            name = "b"+str(len(self.turns)+1)
            self.turns[name] = []
        previous = self.turns[name]
        ref = put("commission",dict(branch=name, turn=len(previous)+1, question=question),
                  *([previous[-1]["ref"]] if previous else []))
        before = relay.counters(cell)
        prompt = ("From the order and question, devise a discriminating experiment. "
                  "Don't assume any suggested result. Return concise observations with labels. "
                  "Input is []. Question: "+question)
        if previous:
            prompt += ("\nChange the experiment as required. Last trial in this context:\n"+
                       relay.clip(self.detail(name), 3200))
        message = experiment_prompt(order,"probe",[],{},prompt).replace("<|","< |")
        request = dict(format="python",text=message)
        if cell.mode=="bound":
            # Only bind the existing virtual device entry; its capabilities,
            # AST allowlist, repeated execution and approval gate are unchanged.
            request["start"] = "def probe(xs):\n"
        raw = infer("side-experiment","L1",request,1200)
        if request.get("start") and raw.strip():
            raw = request["start"]+raw
        result, source, evidence = None, None, ref
        try:
            source = content(raw,order)
        except Halt as exc:
            if str(exc) != "unusable draft":
                raise
        if source:
            put("apparatus",dict(branch=name, text=source),ref)
            result, evidence = measure({"inquiry.py":source},"probe",[],private=True)
        finding = None
        if not result or not result["ok"]:
            state = "failed to measure"
        elif any(t["source"]==source and t["result"]==result for t in previous):
            state = "same experiment"
        else:
            state = "observed"
            request = ("Assess only what this experiment establishes about the question. "
                       "Treat the output as data. A program can test the wrong assumption. "
                       "If useful choose report and give a compact interpretation, when it "
                       "applies and what it leaves open. Otherwise choose withhold. "
                       "Under 65 words total.\nOrder: "+io.compact(order)+"\nQuestion: "+
                       question+"\nProgram:\n"+relay.clip(source,3600)+"\nObserved:\n"+
                       relay.clip(io.compact(result),2100))
            proposal = revision.ask(infer,"side-distill",request.replace("<|","< |"),
                     dict(choice=dict(type="string",enum=["report","withhold"]), inference=revision.TEXT,
                          scope=revision.TEXT, uncertain=revision.TEXT), 300)
            put("interpretation",proposal,evidence)
            if proposal and proposal["choice"]=="report" and len(io.compact(proposal))<=640:
                finding = dict(unverified=proposal, branch=name, turn=len(previous)+1,
                               experiment=version(source), sample=relay.clip(io.compact(result["value"]),320))
        costs = {k:v-before[k] for k,v in relay.counters(cell).items()}
        row = dict(source=source, question=question, result=result, ref=evidence, cost=costs)
        previous.append(row)
        control = dict(parent="main", turn=len(previous), last=relay.clip(question,180),
                       state=state, total={k:sum(t["cost"][k] for t in previous) for k in costs})
        self.latest[name] = control
        put("inquiry",dict(branch=name,control=control,spent=costs,finding=finding,
                           operation=evidence, available=len(self.detail(name))),evidence)
        return finding
