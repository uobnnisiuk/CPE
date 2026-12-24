"""Separate contracts for a tool argument and the prose deliverable."""
from ..plant import decode, require, version


def request(brief, ws, intent):
    # Supply diagnostics, not the previous program or a proposed answer as a prefix.
    defects = []
    for name, entry in list(ws.observations.items())[-2:]:
        data = entry["data"]
        result = data["result"]
        defects.append(name+" "+data["method"]+" "+result["status"]+
                       " "+result.get("reason",""))
    text = (
        "Your single job is to call the read-only SQLite tool for the TABLE part of a larger order. "
        "A separate writer will handle the customer-facing text later. "
        "You have no database connection yourself. Tables listed below are already loaded.\n"
        "Customer order and schema follow:\n"+brief+
        "\nEnd of materials. Prior tool diagnostics:\n"+"\n".join(defects)+
        "\nTentative objective: "+intent[:320]+
        "\nExtract only what needs to be in the table. State it briefly in goal. "
        "Set sql to ONE complete SQLite SELECT using the actual table and column names above. "
        "Read the values from rows. Do not hardcode records. Use single quotes for string values, "
        "AS for named outputs, at most 16 rows. No Markdown, commentary, or multiple statements in sql.")
    props = dict(goal=dict(type="string"),sql=dict(type="string"))
    return dict(format="json",text=text,schema=dict(type="object",required=list(props),
                properties=props,additionalProperties=False))


def argument(text):
    call = decode(text.encode())
    require(type(call) is dict and call.keys()=={"goal","sql"} and
            all(type(v) is str and 1 <= len(v.strip()) <= 3200 and "<|" not in v and "\x00" not in v
                for v in call.values()), "invalid tool proposal")
    version(call)
    return call["goal"], call["sql"].strip()


def writer(prompt):
    props = dict(report=dict(type="string"))
    text = ("You are writing just the prose component. The table is being delivered separately.\n"
            +prompt+
            "\nReturn a JSON object with a single report string containing one self-contained paragraph. "
            "Never append the table. Use plain ASCII and spell out units. Check each comparison against the correct column before answering.")
    return dict(format="json", text=text, schema=dict(type="object", required=list(props),
                properties=props, additionalProperties=False))


def paragraph(text):
    doc = decode(text.encode())
    require(type(doc) is dict and doc.keys()=={"report"} and type(doc["report"]) is str, "bad report contract")
    return doc["report"]
