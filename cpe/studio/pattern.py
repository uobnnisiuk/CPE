"""Build a reusable working relation before writing a final query. No new SQL authority."""
import re

from ..plant import version
from . import instruments as io, links, tables
from .session import allowance


def request(brief, correction):
    text = (brief+"\nBuild a working table for yourself in SQLite. Later you can group and sort it. "
            "First decide the unit of observation, the join keys and eligibility. Translate policy "
            "into formulas in the proper order. For example, a benefit with a per-event limit must "
            "be capped for each event BEFORE totals. Keep the entity names, flags, raw quantities "
            "and calculated fields needed later. Preserve zero-contribution rows if required. "
            "Consider unmatched records. Keep exceptions in mind. Use a descriptive AS name per "
            "column, single quotes for values, CAST or 1.0 * for real division. One SELECT only, "
            "no WITH, LIMIT, nested statements or comments. Max ten columns. Do not aggregate here. "
            "Explain row semantics briefly in grain, then put the query in sql. "
            "Tables are already loaded exactly as named in the material.")
    if correction:
        text += "\nRestart. Address this earlier failure: "+correction[:430]
    return dict(format="json", text=text, schema=links.format_object(dict(
        grain=dict(type="string"), sql=dict(type="string"))))


def view(result, cap):
    sample = dict(columns=result["columns"], rows=[], status=result["status"])
    for row in result["rows"]:
        if len(io.compact(sample)) + len(io.compact(row)) + 30 > cap:
            break
        sample["rows"].append(row)
    sample["omitted"] = len(result["rows"]) - len(sample["rows"])
    return sample


def output(brief, source, sample, feedback):
    fields = {name:dict(type="string") for name in ("method","columns","tail")}
    text = (brief+"\nIntermediate relation staged, defined as:\n"+source+
            "\nObserved column names and up to five rows (sample only, possibly empty; source effects are assessed on the full query):\n"+io.compact(sample)+
            "\nProduce exactly the requested CSV using ALL staged rows. Check what each record means. "
            "If the intermediate relation is wrong, explain in method and use REBUILD for columns. "
            "Otherwise describe your method briefly. The system will insert the FROM clause as follows:\n"
            "SELECT {columns} FROM staged {tail}\n"
            "Return columns as SQLite expressions separated by commas using ONLY the observed names "
            "with AS for exact output names. No SELECT or FROM. Use 1.0 * for real division. "
            "Put WHERE, GROUP BY, HAVING and ORDER BY clauses as needed in tail, empty if none. "
            "Respect column order, grouping unit, rounding policy and row order. Use single quotes "
            "for text literals. No comments or semicolons.")
    if feedback:
        text += "\nRepair your earlier outer query: "+feedback[:800]
    return dict(format="json", text=text, schema=links.format_object(fields))


def read(message, answer):
    row = links.read_reply(answer, message["schema"]["properties"])
    if not row or not all(type(v) is str and len(v)<=2200 and (v.strip() or k=="tail")
                          and "<|" not in v and "\x00" not in v for k,v in row.items()):
        return None
    return {k:v.strip() for k,v in row.items()}


def build(parts, source):
    columns, tail = parts["columns"], parts["tail"]
    if (columns.upper()=="REBUILD" or re.match(r"(?i)select\b", columns) or
            re.search(r"(?i)\b(?:from|join|union|select)\b|;|--|/\*", columns+" "+tail) or
            (tail and not re.match(r"(?i)(where|group by|having|order by|limit)\b", tail))):
        return None
    # This only assists argument construction. The isolated worker owns SQL validation.
    query = "SELECT "+columns+"\nFROM (\n"+source+"\n) AS staged\n"+tail
    return query if len(query)<=3200 else None


def attempt(cell, order, brief, ws, correction, infer, dispatch):
    """Never publish a preview. Every finished composition is recomputed on the full inputs."""
    def query(code):
        device = tables.DEVICES["sql"]
        return dispatch("measure", "L1", lambda:cell.tool("L1",device.spec,order,code),
                        ["sql",code,version(order)])

    message = request(brief, correction)
    plan = read(message, infer("working-table","L1",message,610))
    source = plan["sql"].rstrip(";").strip() if plan else ""
    if (not re.match(r"(?i)select\b",source)
            or re.search(r"(?i)\blimit\b|;|--|/\*", source)):
        return None,"Invalid working relation. Use one simple SELECT."

    preview = "SELECT * FROM (\n"+source+"\n) AS staged LIMIT 5"
    result = query(preview)
    ref = version([version(order),source,result])
    ws.record("preview",dict(input=source, grain=plan["grain"]),
              dict(ref=ref, observation=result, scope="preview only"))
    if result["status"] not in ("sensitive","inconclusive") or not result.get("columns"):
        return None, result.get("reason","empty or unconfirmed working relation")
    sample = view(result, 1400)
    feedback = ""
    for i in range(2):
        left = allowance(cell)
        if left["tools"]<3 or left["calls"]<3 or left["tokens"]<6300:
            break
        message = output(brief,source,sample,feedback)
        answer = infer("reduce","L1",message,440)
        parts = read(message,answer)
        if parts and parts["columns"].upper()=="REBUILD":
            return None,parts["method"]
        final = build(parts,source) if parts else None
        if not final:
            feedback = "Use only expressions in columns and optional clauses in tail. No FROM."
            continue
        result = query(final)
        ws.save_probe(order, "sql", final, parts["method"], result)
        name = next(reversed(ws.observations))
        ws.record("reduce",dict(input=parts,preview=ref),dict(name=name,ref=ws.observations[name]["ref"]))
        if name in ws.available():
            return name, ""
        feedback = answer[:550]+" "+result.get("reason","empty or unconfirmed result")
    return None,feedback or "reserve"


def solution(cell, order, brief, ws, infer, dispatch, review):
    correction = ""
    for i in range(2):
        left = allowance(cell)
        if (left["calls"]<4 or left["tools"]<4 or left["tokens"]<9400 or
                cell.totals["plan_calls"]>=cell.plan_ceiling):
            break
        cell.log.send("control","L3","L2","Route",proposal=dict(action="construct",reason=correction),
                      budget=left,state=version(ws.__dict__))
        name, correction = attempt(cell,order,brief,ws,correction,infer,dispatch)
        if name:
            entry = ws.observations[name]
            note = review(brief,entry["data"],infer,complete=True)
            ws.record("review",entry["ref"],note)
            if note["action"]=="keep":
                return name
            correction = note["reason"]
    return None
