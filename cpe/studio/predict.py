"""Challenge a supported declaration only where one-field alternatives also pass."""
from ..plant import encode, version
from . import finite, forward, instruments as io, lab_worker, reinvest

LIMIT = 720


def request(order,prompt):
    task = ("Complete only the indented body of predict(xs). The proposed integers in "
            "field order "+io.compact(order["fields"])+" may include reported outcomes. "
            "From the documents determine which fields have a unique required value given "
            "the others. For each such field compute its required integer independently "
            "from the other fields. Never use the field itself in its calculation. "
            "Return a flat Python dict with those exact field names and computed integers. "
            "Omit free choices. If none can be derived return {}. No comments or search.")
    text = prompt(order,"predict",[],{},task).replace("with xs=[]","with xs in field order",1)
    return dict(format="python",start="def predict(xs):\n"+finite.unpack(order["fields"]),
                text=text.replace("<|","< |"))


def alternatives(files,first,run):
    rows = [first]
    for i,x in enumerate(first):
        for v in (x-1,x+1):
            if abs(v)<=1000000:
                rows.append(first[:i]+[v]+first[i+1:])
    code = forward.sample(files,rows)
    if not lab_worker.valid(code,"compare_rows",[]):
        return None
    flags = forward.verdicts(run(code,"compare_rows",[]),rows)
    if not flags or not flags[0]:
        return None
    return [r for r,f in zip(rows[1:],flags[1:],strict=True) if f]


def reconsider(fields,first,others,files,source,run):
    # A changed claim must not also change its own predicted value.
    report = dict(selected=first)
    def compute(xs):
        program = {"predict.py":source}
        if lab_worker.valid(program,"predict",xs):
            res = run(program,"predict",xs)
            value = res.get("value")
            if (res["ok"] and type(value) is dict and set(value)<=set(fields)
                    and all(type(v) is int and abs(v)<=1000000 for v in value.values())):
                return value
    prediction = report["prediction"] = compute(first)
    if not prediction:
        return report
    conflicts = [i for i,k in enumerate(fields) if k in prediction and prediction[k]!=first[i]]
    if len(conflicts)!=1:
        return report
    i, = conflicts
    evidence = next((r for r in others if r[i]!=first[i]),None)
    if not evidence:
        return report
    key = fields[i]
    report.update(field=key,challenge=evidence,second=compute(evidence))
    if not report["second"] or report["second"].get(key)!=prediction[key]:
        return report
    proposal = first[:i]+[prediction[key]]+first[i+1:]
    repeat = report["repeat"] = compute(proposal)
    report["proposal"] = proposal
    if (repeat and repeat.keys()==prediction.keys()
            and all(repeat[k]==v for k,v in zip(fields,proposal,strict=True) if k in repeat)):
        res = run(files,"probe",proposal)
        report["supported"] = res["ok"] and res["value"] is True
        if report["supported"]:
            report["selected"] = proposal
    return report


def review(cell,order,files,origin,first,integrate,current,put,infer,observe,prompt):
    from . import design
    if not reinvest.fits(cell,[LIMIT],6):
        return
    refs = []
    def run(program,entry,xs):
        raw,ref = observe(program,entry,xs,private=True)
        refs.append(ref)
        return raw
    others = alternatives(files,first,run)
    anchor = put("same-check",dict(first=first,others=others,checker=version(files)),origin,*refs)
    if not others or not reinvest.fits(cell,[LIMIT],5):
        return
    msg = request(order,prompt)
    source = msg["start"]+infer("predict","L1",msg,LIMIT)
    link = put("predict",dict(order=version(order),message=version(msg),source=source),anchor)
    if not reinvest.fits(cell,[],5):
        return
    report = reconsider(order["fields"],first,others,files,source,run)
    ref = put("predicted",dict(report=report,program=link),link,anchor,*refs)
    if report["selected"]!=first:
        row = dict(zip(order["fields"],report["selected"],strict=True))
        design.adopt((encode(row).decode(),ref),current,integrate,put,"project")
        return "recomputed declaration"
