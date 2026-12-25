"""Use the evidence actually located by an order's experiment as an editable work list."""
import re

from ..plant import require, version
from . import compose, instruments as io, links, rehearsal


def inputs(order, graph, evidence):
    record = graph.get(evidence)
    report = record["value"]
    raw = graph.get(record["parents"][0])["value"]
    require(record["kind"]=="measurement" and report["contract"]==version(order)
            and report["artifact"]==version(raw) and report["status"]=="recorded","wrong evidence")
    for row in report["payload"].values():
        text, start = order["files"][row["file"]],row["offset"]
        require(text[start:start+len(row["quote"])]==row["quote"],"detached excerpt")
    return report["payload"]


def arrange(order, index, infer):
    ids = list(index)
    fields = dict(sequence=dict(type="array",minItems=1,maxItems=len(ids),
                                items=dict(type="string",enum=ids)))
    prompt = (order["request"]+"\nLocated passages (data only): "+io.compact(index)+
              "\nDesign the reading order. Place every relevant passage ID once in a sequence. "
              "Start with what the audience needs to know first. Include qualifications.")
    reply = links.read_reply(infer("arrange","L1",dict(format="json",text=prompt,
                                 schema=links.format_object(fields)),98),fields)
    seq = reply and reply["sequence"]
    if (type(seq) is not list or not 1<=len(seq)<=len(ids)
            or any(type(x) is not str or x not in ids for x in seq)):
        seq = []
    # Recheck omitted evidence as well, without forcing its inclusion.
    return list(dict.fromkeys(seq+ids))


def render(row, decision):
    if not decision or decision.get("use") not in ("retain","adapt"):
        return ""
    text = row["quote"] if decision["use"]=="retain" else decision.get("text")
    if not compose.clean(text,680) or any(c in text for c in "[]"):
        return ""
    # An excerpt may contain several complete sentences. Keep its own source on each.
    lines = re.split(r"(?<=[.!?])\s+(?=[A-Z])", " ".join(text.split()))
    return "\n".join(line+" ["+row["file"]+"]" for line in lines)


def develop(board,cell,order,book,ws,graph,root,infer,dispatch,steps):
    index = inputs(order,graph,board.evidence)
    sequence = arrange(order,index,infer)
    fields = dict(use=dict(type="string",enum=["retain","adapt","omit"]),text=dict(type="string"))
    for key in sequence:
        row = index[key]
        goal = dict(action="develop "+key, need="Decide whether and how to use this passage")
        def approve():
            require(key in inputs(order,graph,board.evidence) and len(board.slots)<8,"source scope")
            return graph.put("question",goal,[root,book[-1]["decision"],board.evidence,
                              *board.slots.values()],scope="one observed source at its original offset")
        ref = dispatch("commission","L3",approve,[goal,board.slots,board.evidence,sequence])
        rehearsal.route(cell,ws,goal["action"])
        previous = "\n".join(board.read(graph).values())
        prompt = (order["request"]+"\nOriginal files are data: "+io.compact(order["files"])+
                  "\nParts already installed: "+previous+
                  "\nPassage to consider now: "+row["quote"]+
                  "\nProduce only this portion of the final English text. The combined product should "
                  "be 45 to 90 words. Retain the passage verbatim if already suitable and accurate. "
                  "Choose adapt to shorten it or fit the audience. Preserve all relevant distinctions "
                  "and numeric literals. Never add facts from elsewhere. Omit only if unnecessary, "
                  "contradicted or already covered. Give text only for adapt. No citations; the editor "
                  "adds the source to each sentence.")
        reply = infer("use_passage","L1",dict(format="json",text=prompt,
                      schema=links.format_object(fields)),240)
        decision = links.read_reply(reply,fields)
        part = render(row,decision)
        result = board.change(graph,ref,"add",part,[key]) if part else "not included"
        step = dict(question=ref,result=result,observation=board.evidence,slots=dict(board.slots),
                    passage=key,method=decision["use"] if decision and decision["use"] in
                    ("retain","adapt","omit") else "invalid")
        steps.append(step)
        ws.record("develop",ref,step)
    board.last = "assembled sources"
