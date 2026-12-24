"""Reopen a doubtful interpretation before technical QA. Never edit the only copy."""
import re

from ..plant import Halt, decode, require, version
from . import desk, differential, grounds, instruments as io, links, preserve, packet, session, tables
from .lineage import Lineage
from .work import content


def parts(kind, body):
    if kind in (io.CODE, "argument"):
        return [body]
    if kind == "writing":
        return body.splitlines(keepends=True)
    return re.findall(r".+?(?:[.?!](?:\s+|\Z)|\Z)", body, re.S)


def conflict(order, brief, body, observation, infer):
    """Model advice can target one unit only. It cannot name a source path or set a gate."""
    units = parts(order["kind"], body)
    require(1 <= len(units) <= 64 and "".join(units)==body, "unbound claim")
    numbered = "\n".join(f"{i}. {s.strip()}" for i,s in enumerate(units,1))
    props = dict(unit=dict(type="string",enum=[str(i) for i in range(1,len(units)+1)]),
                 reason=dict(type="string"), action=dict(type="string",enum=["keep","revise"]),
                 revision=dict(type="string"))
    by_kind = {
        "investigation": ("The report and table are distinct. Test whether each CLAIM uses the "
                          "right subjects, columns, units and direction. Comparing two subjects on one "
                          "measure does NOT give the gap between measures for the same subject. "
                          "Remove any false comparison. For a correction return just ONE substitute "
                          "sentence (or empty to delete a redundant false claim). No new figures."),
        "writing": ("Each line must attribute all of its claims to the right sources. Check scope, "
                    "updates, exceptions and omissions against the entire order. Correct ONE line, "
                    "including its trailing [filename.md] citations."),
        "argument": ("Test quantifiers, assumptions, and implications. One matching example cannot prove "
                     "a general statement. A faulty alternative is possible. For a correction give the "
                     "complete short rigorous reply only, no fences."),
        io.CODE: ("An alternative is a hypothesis, not an oracle. Check whether the input is in scope. "
                  "Decide which behavior is required from the specification. For a correction describe "
                  "the precise change. A separate programmer will write the function.")
    }
    prompt = (brief+"\n\nCandidate (untrusted, line numbers are for selection only):\n"+numbered+
              "\n\nIndependent work context, not an answer key:\n"+observation+
              "\n\nIdentify the single most consequential potential error in the candidate. "
              "Pick its unit number. Explain briefly using the source or operands. "
              "Keep unless there is a concrete defect. If keeping, leave revision empty. "+
              by_kind[order["kind"]])
    msg = dict(format="json",text=prompt,schema=dict(type="object", properties=props,
               required=list(props),additionalProperties=False))
    raw = infer("interpret", "L3", msg, 480)
    try:
        out = decode(raw.encode())
        require(type(out) is dict and out.keys()==props.keys() and all(
            type(v) is str and len(v)<3200 and "<|" not in v for v in out.values())
            and out["unit"] in props["unit"]["enum"] and out["action"] in props["action"]["enum"]
            and out["reason"].strip(), "bad advice")
        version(out)
        return out
    except (ValueError, Halt, RecursionError):
        return None


def replace_part(kind, body, decision):
    units = parts(kind, body)
    i = int(decision["unit"])-1
    require(0 <= i < len(units) and "".join(units)==body, "unknown target")
    new = decision["revision"].strip()
    if kind in ("writing", "investigation"):
        require("\n" not in new and "\r" not in new, "unscoped patch")
        if new:
            new += units[i][len(units[i].rstrip()):]
    return "".join(units[:i]+[new]+units[i+1:])


def evidence_view(result, keys, budget):
    """Project complete observations instead of cutting off operands or quotation boundaries."""
    rows = [result["scope"]]
    for key in keys:
        for item in result[key]:
            line = key + " " + io.compact(item)
            if sum(map(len, rows)) + len(rows) + len(line) <= budget:
                rows.append(line)
    return "\n".join(rows)


def revisit(cell, order, material, infer, dispatch, exercise):
    """L2 operates within the current order and allowance, before all release authority."""
    kind = order["kind"]
    report = kind=="investigation"
    parent = material["current"]
    graph = Lineage()
    root = graph.put("order", version(order), scope="only this G1")
    source = {name:graph.put("attachment", [name,version(text)], [root], scope="as supplied")
              for name,text in order["files"].items()}
    inputs = [root, *source.values()]
    draft = graph.put("candidate", version(parent), inputs, scope="unaccepted")
    record = material["reasoning"] = dict(graph=graph.__dict__, before=parent, outcome="reserve")
    ws = material["workspace"]
    left = session.allowance(cell)
    mapped = kind in ("writing","investigation") and cell.mode == "bridge"
    transplant = cell.mode in ("splice","loom","pickup","refit")
    screen = cell.mode in ("pickup","refit")
    compare_old = kind==io.CODE and (cell.mode=="mirror" or transplant)
    costs = {io.CODE:(2,2) if compare_old else (3,3),"argument":(2,2),"writing":(2,2),"investigation":(2,2)}
    calls, tools = costs[kind]
    last = ws["versions"][-1]
    require(ws["shelf"][last["name"]] == parent and last["digest"] == version(parent)
            and material["diagnostic"] == last["check"], "stale work item")
    if (material["terminal"]=="limit" or
            material["diagnostic"]["verdict"]!="Pass" or left["calls"]<calls or left["tools"]<tools
            or cell.totals["plan_calls"]>=cell.plan_ceiling or left["output"] < (1650 if kind==io.CODE and not compare_old else calls*480)
            or left["tokens"]<calls*3200):
        return material

    def route(action):
        cell.log.send("control","L3","L2","Route", proposal=dict(action=action, draft=draft),
                      budget=session.allowance(cell),state=version(graph.__dict__))
    def use(device,*args):
        return dispatch(device.spec.operation,"L1",lambda:cell.tool("L1",device.spec,*args),args)

    brief = desk.briefing(order) if report else session.brief(order)
    body = parent
    def alternative(message, tokens):
        reply = infer("alternative", "L1", message, tokens)
        try:
            return content(reply, order)
        except Halt as exc:
            if str(exc) != "unusable draft":
                raise
            cell.totals["rejected"] += 1
            record["outcome"] = "unusable alternative"
            return None

    basis = list(inputs)
    if report:
        route("compare axes")
        link = ws["bindings"][ws["versions"][-1]["name"]]
        observation = ws["observations"][link["measurement"]]
        measurement = tables.retrieve(order, observation, link["ref"])
        files = decode(parent.encode())
        sheet, body = files["table.csv"], files["report.txt"]
        require(link["report"]==version(body) and
                packet.make(body, measurement["columns"], measurement["rows"])==parent,
                "unbound report")
        table = graph.put("measurement", dict(receipt=link["ref"], csv=version(sheet)),
                          inputs, scope="replayed, business meaning unverified")
        basis = [table, draft]
        result = use(grounds.AXES,sheet,body)
        view = ("Full data from the candidate table:\n"+sheet+"\n"+
                evidence_view(result, ("reported_differences","other_within_row"), 1650))
    elif compare_old:
        route("compare behavior against installed code")
        hypothesis = order["files"]["module.py"]
        basis.extend([draft, graph.put("reference", hypothesis, [source["module.py"]],
                                      scope="installed behavior, known defect")])
        result = use(differential.DEVICE, order, parent, hypothesis, preserve.probes(order))
        matches = preserve.witnesses(result)
        view = "Only revert behavior the requirements say to preserve."
    elif kind == io.CODE:
        route("alternate implementation")
        message = dict(format="python",text=brief+"\nImplement independently from requirements. "
                       "Check boundaries and preserved behavior. Return the complete function only.")
        hypothesis = alternative(message, 550)
        if hypothesis is None:
            return material
        proposed = graph.put("alternative", hypothesis, inputs, scope="conjecture only")
        basis.extend([draft, proposed])
        result = use(differential.DEVICE, order, parent, hypothesis, [])
        summary = io.compact({k:result[k] for k in ("status","compared","witness")})
        view = ("Alternative implementation:\n"+
                (hypothesis if len(hypothesis)<=2000 else "[omitted due to size]")+
                "\nFirst actual disagreement if any, original means candidate and both may be wrong:\n"+
                (summary if len(summary)<=1200 else "[observation too large, do not infer]"))
    elif kind=="argument":
        route("independent derivation")
        message = dict(format="text",text=brief+"\nWork independently. Derive the decisive step. "
                       "Try to falsify it with an admissible example. State the limits of that check.")
        hypothesis = alternative(message, 380)
        if hypothesis is None:
            return material
        proposed = graph.put("alternative", hypothesis, inputs, scope="unverified reasoning")
        basis.append(proposed)
        result = use(grounds.INDEX,order,hypothesis)
        view = "Tentative independent reasoning:\n"+(hypothesis if len(hypothesis)<=2000 else "[omitted due to size]")+"\n"+evidence_view(result, ("hits",), 950)
    else:
        route("retrieve conditions")
        result = use(grounds.INDEX,order,body)
        basis.append(draft)
        view = evidence_view(result, ("hits",), 1900)
    fact = graph.put("observation",result,basis,scope={
        io.CODE:"only these inputs, no correctness verdict", "argument":"matches are not entailment",
        "writing":"quoted passages only", "investigation":"arithmetic, not applicability"}[kind])
    parents = [draft, fact]
    if mapped:
        units = parts(kind, body)
        if "".join(units) != body:
            record["outcome"] = "unbound units"
            return material
        refs = links.bindings(order, sheet if report else None)
        mapping = links.inspect(units, refs, view, infer)
        if not mapping:
            record["outcome"] = "no usable links"
            return material
        refs_by_unit = {}
        for key, assessment in mapping.items():
            anchor = assessment["source"]
            supplier = source.get(anchor, root)
            if anchor.startswith("row") and not anchor.endswith(".md"):
                supplier = table
            evidence = graph.put("basis", dict(address=anchor, digest=version(refs[anchor])),
                                 [supplier], scope="address and bytes only")
            ref = graph.put("claim", dict(unit=key, text=units[int(key[1:])-1], review=assessment),
                            [draft, fact, evidence], scope="hypothesis, no entailment guarantee")
            refs_by_unit[key] = (ref, evidence)
        key = links.choose(mapping)
        record["priority"] = key
        if not key:
            record["outcome"] = "no actionable contradiction"
            return material
        parents.append(refs_by_unit[key][0])
        route("reconsider against premise")
        choice = links.propose(key, mapping, refs, units, not report, infer)
    elif compare_old:
        if not matches:
            record["outcome"] = "no usable divergence"
            return material
        if transplant:
            from . import bench
            choices = bench.options(hypothesis,body)
            if not choices:
                record["outcome"] = "no reusable expression"
                return material
            if screen:
                from . import edits
                if not any("value" in w["installed"] and "value" in w["candidate"] for w in matches):
                    record["outcome"] = "no comparable output"
                    return material
                trials = use(edits.DEVICE,order,body,result)
                parents.append(graph.put("observation",trials,[draft,fact],
                                         scope="tested modifications, no release authority"))
                choice = edits.decide(brief,body,choices,trials,infer)
                if choice is None:
                    record["outcome"] = "no selected trial"
                    return material
            else:
                choice = bench.select(brief,body,choices,matches,infer)
        else:
            choice = preserve.review(brief,body,matches,infer)
    else:
        choice = conflict(order,brief,body,view,infer)
    if not choice:
        record["outcome"] = "unusable advice"
        cell.totals["rejected"] += 1
        return material
    judgment = graph.put("interpretation",choice,parents,scope="tentative, specific to this draft")
    record.update(judgment=judgment, outcome="retain")
    if choice["action"]=="keep":
        return material
    route("repair interpretation")
    try:
        if transplant:
            next_body = choices[choice["patch"]]["source"]
        elif kind==io.CODE:
            message = dict(format="python",text=brief+"\nCurrent candidate:\n"+parent+
                           "\nPossible issue:\n"+io.compact(choice)+"\n"+view+
                           "\nCheck this advice. Preserve working behavior and return the complete function.")
            if compare_old and (len(message["text"]) > 8200 or "<|" in message["text"]):
                record["outcome"] = "unusable repair context"
                return material
            next_body = content(infer("correct","L1",message,620),order)
        else:
            next_body = replace_part(kind,body,choice)
            require(next_body.strip() and "<|" not in next_body, "empty correction")
        if report:
            files["report.txt"] = next_body
            from ..plant import encode
            updated = encode(files).decode()
        else:
            updated = next_body
    except (Halt, ValueError) as exc:
        if isinstance(exc,Halt) and str(exc) not in ("empty correction","unscoped patch","unusable draft"):
            raise
        record["outcome"] = "patch refused"
        return material
    if updated==parent:
        record["outcome"] = "no change"
        return material
    cell.totals["repairs"] += 1
    if transplant:
        require(result["original"]==version(parent),"wrong comparison parent")
        if screen:
            check = trials["trials"][choice["patch"]]["check"]
            require(check["witness"]==choice["difference"], "trial mismatch")
        else:
            check = use(bench.RETRY,order,updated,result,choice["difference"])
        require(check["candidate"]==version(updated),"wrong repair")
    else:
        check = exercise(updated)
    record.update(attempt=updated, check=check)
    if check["verdict"]!="Pass":
        record["outcome"] = "public regression, retain"
        return material

    # A new version may use the unchanged measurements, never old per-candidate checks.
    graph.withdraw(draft,"candidate superseded")
    next_ref = graph.put("candidate",version(updated), inputs + ([table] if report else []),
                         scope="revised, pending QA")
    graph.put("exercise",check,[next_ref],scope="local checks only")
    if transplant:
        graph.put("restored",dict(prior=draft, operation=choice["operation"], witness=check["witness"]),
                  [next_ref,source["module.py"]],scope="same input on this version only")
    if mapped:
        graph.put("edit",dict(previous=draft, unit=key, replacement=choice["revision"]),
                  [next_ref, refs_by_unit[key][1]], scope="editorial link only, meaning unverified")
    graph.check()
    record.update(outcome="revised", successor=next_ref)
    name = "v"+str(len(ws["versions"])+1)
    ws["shelf"][name] = updated
    ws["versions"].append(dict(name=name,digest=version(updated),check=check))
    if report:
        graph.get(table)
        ws["bindings"][name] = dict(link,report=version(next_body))
    material.update(current=updated,diagnostic=check,changed=updated!=material["first"],terminal="rechecked")
    return material
