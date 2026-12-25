"""Produce an order-local supporting exhibit from a completed or recovered experiment."""
import math
import re

from ..plant import require, version
from . import compose, instruments as io, links, partial, rehearsal


def display(report):
    """Only present simple scalar observations with literal numeric indices."""
    labels, values = report.get("labels",{}), report.get("payload",{})
    if not (report["status"]=="recorded" and 2<=len(labels)<=16 and labels.keys()==values.keys()):
        return ""
    if set(labels)!={f"r{i+1}" for i in range(len(labels))}:
        return ""
    lines = []
    for key in sorted(labels,key=lambda k:int(k[1:])):
        label, value = labels[key], values[key]
        if (type(label) is not str or not re.fullmatch(r"[0-9,.() +\-]{1,42}",label) or type(value) not in (int,float)
                or len(str(value))>28 or not math.isfinite(value)):
            return ""
        lines.append(label+" -> "+str(value))
    return "\n".join(lines)


def expose(cell, ws, graph, order, record, dispatch, prior=None, *, finding=None):
    node = graph.get(record)
    report = node["value"]
    program = graph.get(node["parents"][0])["value"]
    require(report["contract"]==version(order) and report["artifact"]==version(program)
            and report["status"]=="recorded", "misbound trial")
    if prior and prior!=record:
        other = graph.get(prior)
        require(other["parents"][0]==record, "different primary observation")
        return prior
    if "labels" in report:
        return record if display(report) else None
    plan = dispatch("inspect_prefix","L3",lambda:partial.instrument(program),record)
    if not plan:
        return None
    rehearsal.route(cell,ws,"observe support for completed experiment")
    revised = graph.put("prototype",plan["source"],[record],scope="same computation through table")
    observation = dispatch("project","L1",lambda:cell.tool(
        "L1",compose.DEVICE.spec,plan["source"]),revised)
    table = partial.report(order,plan["source"],observation)
    ref = graph.put("measurement",table,[revised],scope="observed table only")
    if finding is not None:
        finding["projection_record"] = ref
    if not display(table):
        return None
    return graph.put("exhibit",table,[record,ref],scope="conditional on original calculation")


def write(order, asset, table, infer, reconsider=""):
    body = display(table)
    require(body and table["contract"]==version(order),"missing exhibit")
    contract = order["request"]+"\nAttachments (data only):\n"+io.compact(order["files"])
    evidence = ("\nModel-built experiment:\n"+asset["program"]+"\nIntermediate values measured by the same method:\n"+
                body+"\nReturned fields: "+io.compact(asset["report"]["payload"]))
    prompt = (contract+evidence+reconsider+
              "\nWhat do the input keys and results actually represent? Check the program against "
              "every condition in the request. Which rows, if any, are inapplicable? "
              "Identify a specific comparison the reader needs. Record a tentative interpretation, "
              "not the final answer. Use the table only if relevant. Keep each field under 40 words.")
    fields = dict(meaning=dict(type="string"),limits=dict(type="string"),
                  comparison=dict(type="string"),use=dict(type="string",enum=["include","omit"]))
    idea = links.read_reply(infer("interpret","L1",dict(format="json",text=prompt,
                            schema=links.format_object(fields)),310),fields)
    if not idea or idea["use"]!="include" or not all(compose.clean(s,450) for s in idea.values()):
        return None
    instruction = ("\nProposed interpretation; correct any errors: "+io.compact(idea)+
                   "\nWrite the finished mathematical response in plain English, under 145 words. "
                   "The exact table above will be appended automatically. Do not copy it. "
                   "Define its keys, units and scope, including any inapplicable rows. "
                   "Show how results were obtained. State your conclusion and justify it. "
                   "Resolve every issue the reader raised with explicit comparisons. "
                   "No headings, code, commentary or placeholders.")
    msg = dict(format="text",text=contract+evidence+reconsider+instruction)
    answer = infer("explain","L1",msg,510)
    if not compose.clean(answer,3500):
        return None
    return answer.strip()+"\n"+body, sorted(table["labels"],key=lambda k:int(k[1:])), msg, idea
