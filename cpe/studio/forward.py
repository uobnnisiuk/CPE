"""Independent, executable proposals for finite designs. No acceptance authority."""
from ..plant import version
from . import instruments as io, lab_worker

LIMIT = 900


def request(order,prompt):
    fields = order["fields"]
    maximum = min(32,240//(len(fields)+1))
    task = ("Complete only the indented body of build(xs). Generate feasible designs by "
            "forward calculation from the sources. Identify the free choices. Loop over their "
            "small integer ranges only. Compute dependent outputs from them in actual operation "
            "order. Use the state and scope at each exception. Enforce all local and total "
            "conditions including the requested final goal. Append each valid design as a list "
            "of integers in this exact field order "+io.compact(fields)+
            ". Return the list of designs, at most "+str(maximum)+
            " different rows, or [] if none found. Do not guess a solution. No commentary.")
    return dict(format="python",start="def build(xs):\n",
                text=prompt(order,"build",[],{},task).replace("<|","< |"))


def proposals(order,result):
    """An unusable run gives no evidence of emptiness."""
    rows = result.get("value")
    if not result["ok"] or type(rows) is not list or len(rows)>32:
        return None
    distinct = []
    for row in rows:
        if (type(row) is not list or len(row)!=len(order["fields"]) or
                any(type(x) is not int or abs(x)>1000000 for x in row)):
            return None
        if row not in distinct:
            distinct.append(row)
    return distinct


def sample(files,rows):
    # Only checked integers reach the caller. The original checker is unchanged.
    call = ("def compare_rows(xs):\n    values = []\n    for point in "+repr(rows)+
            ":\n        values.append(probe(point))\n    return values\n")
    return dict(files,**{"compare_rows.py":call})


def verdicts(result,rows):
    flags = result.get("value")
    if (result["ok"] and type(flags) is list and len(flags)==len(rows)
            and all(type(t) is bool for t in flags)):
        return flags
    return None


def measure(order,source,files,run):
    result,ref = run({"build.py":source},"build")
    rows = proposals(order,result)
    report = dict(producer=version(source),checker=version(files),rows=rows,flags=None)
    links = [ref]
    if rows:
        test = sample(files,rows)
        if lab_worker.valid(test,"compare_rows",[]):
            obs,link = run(test,"compare_rows")
            report["flags"] = verdicts(obs,rows)
            links.append(link)
    return report,links


def pick(report):
    """Absence of agreement is inconclusive."""
    if report["flags"] is not None:
        return next((r for r,f in zip(report["rows"],report["flags"],strict=True) if f),None)
