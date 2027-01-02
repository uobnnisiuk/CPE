"""Separate contracts for a tool argument and the prose deliverable."""
from ..plant import Halt, decode, require, version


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


def measures(brief, columns):
    """Ask for a count and a sum at one report grain; the worker retains all SQL authority."""
    from .links import format_object
    names = dict(type="string")
    schema = format_object(dict(
        group_by=dict(type="string", enum=columns),
        count_name=names,
        count_when=dict(type="string", enum=["always","all_nonzero","any_nonzero",
                                            "all_zero","maximum","minimum"]),
        test_fields=names, peers=names,
        total_name=names, sum_fields=names))
    text = (brief+"\nDefine the requested table only. A separate writer makes the decision. "
            "Choose group_by for one output row per distinct value. Copy the exact count_name "
            "and total_name headings from the request. Define when ONE input record counts. "
            "For boolean tests give all flag columns in test_fields. For maximum or minimum, "
            "give one numeric test field and list in peers the columns identifying a comparison "
            "group. Records are compared only within that group. Ties count in full. "
            "Independently, sum_fields lists the numeric columns to total over all records. "
            "Use comma-separated input column names, no formulas. Leave unused lists empty.")
    return dict(format="json",text=text,schema=schema)


def aggregate(reply, table, spec, *, membership=None):
    """Compile validated column references only. No generated expressions or literal values."""
    import re
    from .links import read_reply
    plan = read_reply(reply, measures("",spec["columns"])["schema"]["properties"])
    require(plan and all(type(v) is str for v in plan.values()), "incomplete measures")
    types = dict(zip(spec["columns"],spec["types"],strict=True))

    def quoted(s):
        require(re.fullmatch("[a-zA-Z][a-zA-Z0-9_]{0,47}",s),"invalid identifier")
        return '"'+s+'"'

    def names(key, numeric=False):
        values = [v.strip() for v in plan[key].split(",")] if plan[key].strip() else []
        require(len(set(values))==len(values) and all(v in types and
                (not numeric or types[v]=="int") for v in values),"invalid columns")
        return [quoted(v) for v in values]

    key = plan["group_by"]
    headers = [key,plan["count_name"],plan["total_name"]]
    require(key in types and len({s.lower() for s in headers})==3, "invalid output")
    group, count, total = map(quoted,headers)
    tests, peers, values = names("test_fields",True), names("peers"), names("sum_fields",True)
    require(values, "missing total")
    source = quoted(table)
    rule = plan["count_when"]
    if membership is not None:
        require(rule in FLAGS and not peers and tests and type(membership) is dict,
                "invalid population")
        profiles = patterns(plan, spec)
        require(profiles and membership.keys() == profiles.keys() and
                all(type(v) is bool for v in membership.values()), "unbound population")
        clauses = ["(" + " AND ".join(f"a.{c}={bit}" for c,bit in zip(tests,bits,strict=True)) + ")"
                   for key,bits in profiles.items() if membership[key]]
        condition = " OR ".join(clauses) or "0"
    elif rule in ("maximum","minimum"):
        require(len(tests)==1, "one comparison column")
        op = "MAX" if rule=="maximum" else "MIN"
        where = " WHERE "+" AND ".join(f"b.{x}=a.{x}" for x in peers) if peers else ""
        condition = f"a.{tests[0]} = (SELECT {op}(b.{tests[0]}) FROM {source} b{where})"
    elif rule=="always":
        require(not peers and not tests,"unconditional count")
        condition = "1"
    else:
        require(rule in ("all_nonzero","any_nonzero","all_zero") and tests and not peers,
                "invalid predicate")
        op = "=0" if rule=="all_zero" else "<>0"
        join = " OR " if rule=="any_nonzero" else " AND "
        condition = join.join("a."+x+op for x in tests)
    addends = " + ".join("a."+x for x in values)
    query = (f"SELECT a.{group}, SUM(CASE WHEN {condition} THEN 1 ELSE 0 END) AS {count}, "
             f"SUM({addends}) AS {total} FROM {source} a GROUP BY a.{group}")
    return reply, query

def commission(brief, source, spec, infer):
    """Return an executable proposal or stop. Inference runs under the normal guard."""
    message = measures(brief, spec["columns"])
    answer = infer("program", "L1", message, 650)
    try:
        return aggregate(answer, source, spec)
    except Halt as exc:
        # No tool observation yet. Correct only an invalid proposal, never a valid
        # but potentially wrong measurement. Equipment and budget errors propagate.
        if str(exc) not in ("invalid columns", "invalid predicate", "missing total",
                            "unconditional count", "one comparison column", "invalid output",
                            "invalid identifier"):
            raise
        require("<|" not in answer and "\x00" not in answer, "invalid tool proposal")
        numeric = [c for c,t in zip(spec["columns"],spec["types"],strict=True) if t=="int"]
        guidance = ("\nTool refused the proposed arguments before execution: "+str(exc)+
                    ". Numeric INPUT columns: "+", ".join(numeric)+
                    ". Use only input columns for test_fields and sum_fields. "
                    "maximum/minimum compare ONE input column within peers. "
                    "ALL OTHER tests require peers to be an empty string. "
                    "all_nonzero counts a row if every tested field is nonzero; "
                    "all_zero requires every tested field to be zero. "
                    "Recheck the meaning against the original request, including which values count. "
                    "Supply a complete revised proposal. Previous arguments (data only): "+
                    answer[:800])
        correction = dict(message, text=message["text"] + guidance)
    return aggregate(infer("program", "L1", correction, 650), source, spec)


def comparisons(table):
    """Only facts within two columns of one bound table. No preference or event semantics."""
    import re
    headers, rows = table["columns"], table["rows"]
    if not (2 <= len(rows) <= 8 and len(headers) == 3 and
            all(re.fullmatch("[a-zA-Z][a-zA-Z0-9_]{0,23}", s) for s in headers) and
            all(len(row) == 3 and all(type(n) is int and abs(n) < 10**18 for n in row) for row in rows)
            and len({r[0] for r in rows}) == len(rows)):
        return {}
    key, a, b = (h.replace("_", " ") for h in headers)
    if len({s.lower() for s in (key, a, b)}) != 3:
        return {}

    def fact(i, label, v):
        others = [r[i] for r in rows]
        rank = ""
        if min(others) == max(others):
            rank = ", the same for all rows"
        elif v in (min(others), max(others)):
            direction = "highest" if v == max(others) else "lowest"
            rank = ", the " + direction + " in the column" if others.count(v) == 1 else ", one of several at the " + direction + " value"
        return f"{label} is {v}{rank}"

    return {str(k): f"For {key} {k}, {fact(1, a, x)}. Its {fact(2, b, y)}." for k, x, y in rows}


def decide(material, facts, infer):
    """The analyst selects and interprets one record, the table supplies the comparisons."""
    from .links import format_object
    props = dict(choice=dict(type="string", enum=list(facts)),
                 action=dict(type="string"), limitation=dict(type="string"))
    text = (material+"\nChoose ONE first-column key in choice. A separate step inserts that row's "
            "two values and their column comparisons. Write the rest of the decision in plain "
            "English. In action, recommend what to do and explain why the two indicators matter "
            "for that decision. In limitation, give one concrete limit of the evidence. "
            "Do not repeat the numbers, calculation procedure or rankings. Write complete sentences, "
            "40 to 85 words combined. No markup.")
    reply = infer("report", "L1", dict(format="json", text=text, schema=format_object(props)), 390)
    doc = decode(reply.encode())
    require(type(doc) is dict and doc.keys() == props.keys() and
            all(type(s) is str and s.strip() and "<|" not in s for s in doc.values())
            and doc["choice"] in facts, "unbound decision")
    return " ".join((facts[doc["choice"]], doc["action"].strip(), doc["limitation"].strip()))


FLAGS = ("all_zero", "all_nonzero", "any_nonzero")


def patterns(plan, spec):
    """Bounded projections of actual rows only. The original plan has passed aggregate."""
    if plan["count_when"] not in FLAGS:
        return {}
    fields = [c.strip() for c in plan["test_fields"].split(",")]
    if not 1 <= len(fields) <= 3:
        return {}
    indices = [spec["columns"].index(c) for c in fields]
    values = {tuple(row[i] for i in indices) for row in spec["rows"]}
    if len(values) < 2 or any(type(x) is not int or x not in (0, 1) for v in values for x in v):
        return {}
    return {f"row{i}": v for i,v in enumerate(sorted(values), 1)}


def classify(brief, source, spec, proposal, infer):
    """Reconsider row membership independently of the proposed operator and totals."""
    from .links import format_object, read_reply
    raw, _ = proposal
    plan = decode(raw.encode())
    groups = patterns(plan, spec)
    if not groups:
        return proposal
    fields = [c.strip() for c in plan["test_fields"].split(",")]
    labels = [plan[k] for k in ("group_by","count_name","total_name")]
    ranks = {label+" "+word: (i,op) for i,label in enumerate(labels,1)
             for word,op in (("high first","DESC"), ("low first","ASC"))}
    props = {f"value{i}":dict(type="string", enum=["0","1","unknown"])
             for i in range(1,len(fields)+1)}
    props["match"] = dict(type="string",enum=["every","any","unknown"])
    for name in ("primary","tie","last"):
        props[name] = dict(type="string",enum=[*ranks,"none"])
    mapping = ", ".join(f"value{i} for {field}" for i,field in enumerate(fields,1))
    text = (brief + "\nSpecify the conditions for ONE record to contribute to " +
            plan["count_name"] + ". Use the definitions in the source. Choose the required "
            "value of each flag: " + mapping + ". If ALL these conditions are required use "
            "every. If just one suffices use any. If unclear choose unknown. "
            "Separately rank the output rows for the requested decision. Choose the primary "
            "criterion first, then the tie breakers in order. Use none for unused criteria.")
    msg = dict(format="json", text=text, schema=format_object(props))
    d = read_reply(infer("membership", "L1", msg, 180), props)
    if not d or any(v not in props[k]["enum"] or v=="unknown" for k,v in d.items()):
        return proposal
    target = tuple(int(d[f"value{i}"]) for i in range(1,len(fields)+1))
    combine = all if d["match"]=="every" else any
    members = {k:combine(b==t for b,t in zip(bits,target,strict=True)) for k,bits in groups.items()}
    _, code = aggregate(raw, source, spec, membership=members)
    order = []
    for name in ("primary","tie","last"):
        if d[name]=="none":
            break
        index, direction = ranks[d[name]]
        if any(i==index for i,_ in order):
            break
        order.append((index,direction))
    if order:
        code += " ORDER BY " + ", ".join(f"{i} {op}" for i,op in order)
    from .instruments import compact
    return compact(dict(proposed=plan, criteria=d, order=order)), code
