"""Measure the effect of forgetting one update. No guessed prefix oracle."""
import ast

from ..generative.worker import exact
from ..plant import version
from . import blocks, lab_worker
from .workshop import combine


def sites(source):
    """Simple scalar carried through a sequential loop. Exclude ambiguous control flow."""
    if len(source.encode()) > 6000 or "cpe_path" in source:
        return
    try:
        fn, = ast.parse(source).body
    except (SyntaxError, ValueError, RecursionError, OverflowError):
        return
    if not isinstance(fn,ast.FunctionDef) or not isinstance(fn.body[-1],ast.Return):
        return
    last = fn.body[-1]
    if not isinstance(last.value,ast.Name) or last.lineno == fn.lineno:
        return
    # Start closest to the final read. An earlier loop may compute discarded values.
    lines = source.splitlines()
    for pos in reversed(range(len(fn.body)-1)):
        loop = fn.body[pos]
        if not isinstance(loop,ast.For) or loop.orelse or loop.body[0].lineno==loop.lineno:
            continue
        it = loop.iter
        if (isinstance(it,ast.Call) and isinstance(it.func,ast.Name) and it.func.id=="enumerate"
                and len(it.args)==1 and not it.keywords):
            it = it.args[0]
        if not isinstance(it,ast.Name) or it.id!="xs" or any(isinstance(n,(ast.Continue,ast.Break,
                ast.Return,ast.While)) for n in ast.walk(loop)):
            continue
        if not any(isinstance(n,ast.Name) and n.id==last.value.id for n in ast.walk(loop)):
            continue
        tab = lines[loop.lineno-1][:loop.col_offset]
        inner = lines[loop.body[0].lineno-1][:loop.body[0].col_offset]
        if tab.strip() or inner.strip() or not lines[last.lineno-1].startswith(tab+"return "):
            continue
        assigned = {n.id for n in ast.walk(loop.target) if isinstance(n,ast.Name)}
        for stmt in reversed(fn.body[:pos]):
            writes = {n.id for n in ast.walk(stmt) if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store)}
            if (isinstance(stmt,ast.Assign) and len(stmt.targets)==1
                    and isinstance(stmt.targets[0],ast.Name) and isinstance(stmt.value,ast.Constant)
                    and type(stmt.value.value) is int and abs(stmt.value.value)<=1000000):
                key = stmt.targets[0].id
                uses = [n.ctx for n in ast.walk(loop) if isinstance(n,ast.Name) and n.id==key]
                read = any(isinstance(c,ast.Load) for c in uses) or any(
                    isinstance(n,ast.AugAssign) and isinstance(n.target,ast.Name) and n.target.id==key
                    for n in ast.walk(loop))
                if key not in assigned and read and any(isinstance(c,ast.Store) for c in uses):
                    yield dict(state=key,initial=stmt.value.value,loop=loop.lineno,end=loop.end_lineno,
                               result=last.lineno,output=last.value.id,tab=tab,inner=inner)
            assigned.update(writes)


def rewrite(source,site,*,step=None,guard=None):
    """A production edit is separate from both instrumented versions."""
    lines = source.splitlines()
    key,initial,indent = site["state"],site["initial"],site["inner"]
    if guard:
        assert guard in ("<",">")
        lines.insert(site["end"],f"{indent}if {key} {guard} {initial}: {key} = {initial}")
    else:
        lines[site["result"]-1] = site["tab"]+"return ["+site["output"]+", cpe_path]"
        extra = [f"{indent}cpe_path.append({key})"]
        if step is not None:
            extra.append(f"{indent}if len(cpe_path) == {step}: {key} = {initial}")
        lines[site["end"]:site["end"]] = extra
        lines.insert(site["loop"]-1,site["tab"]+"cpe_path = []")
    return "\n".join(lines)+"\n"


def opportunity(order,d,name):
    if not name or name not in d["units"] or len(d["text"].encode())>8192:
        return
    tests = next(a["tests"] for a in order["api"] if a["name"]==name)
    if not all(type(t["expected"]) is list and len(t["args"][0])==len(t["expected"])<=30
               and all(type(x) is int for x in t["args"][0]+t["expected"]) for t in tests):
        return
    outputs = blocks.existing(tests,name,d["trace"])
    if not outputs:
        return
    passed,failed = {},[]
    for i,(t,ys) in enumerate(zip(tests,outputs,strict=True)):
        xs = t["args"][0]
        if not xs:
            continue
        if ys==t["expected"]:
            passed[tuple(xs)] = i
        else:
            j = next(k for k,(a,b) in enumerate(zip(ys,t["expected"])) if a!=b)
            if j:
                failed.append((len(xs),j,i))
    if not failed or not passed:
        return
    _,j,i = min(failed)
    site = next(sites(d["units"][name]),None)
    if site:
        return site,tests,outputs,i,j,list(passed.values())


def experiment(job,d,name,measure,*,behavior=False):
    """One failed complete log, at most four interventions and two shorter comparisons."""
    site,tests,outputs,i,j,passed = job
    xs = tests[i]["args"][0]
    expected,actual = tests[i]["expected"],outputs[i]
    report = dict(unit=name,site=site,case=i+1,xs=xs,required=expected,actual=actual,
                  mismatch=j+1,attempts=[],controls=[],outcome="unavailable")
    source = d["units"][name]

    def run(seq,at=None):
        files = {"product.py":combine(d,name,rewrite(source,site,step=at))}
        if not lab_worker.valid(files,name,seq):
            return
        raw = measure(files,name,seq)
        v = raw.get("value")
        if (raw.get("ok") and type(v) is list and len(v)==2 and
                all(type(row) is list and len(row)==len(seq) and all(type(x) is int
                    and abs(x)<=1000000 for x in row) for row in v)):
            return v

    base = run(xs)
    if not base or not exact(base[0],actual):
        return report,None
    path = report["path"] = base[1]
    origin = site["initial"]
    report["outcome"] = "no responsive update"
    for at in range(j,max(j-4,0),-1):
        if path[at-1]==origin:
            continue
        other = run(xs,at)
        if not other or path[:at]!=other[1][:at]:
            report["outcome"] = "unavailable"
            return report,None
        changed = next((k+1 for k,(a,b) in enumerate(zip(actual,other[0])) if a!=b),None)
        report["attempts"].append(dict(after=at,first=changed,observed=other[0]))
        if changed==j+1 and other[0]==expected:
            break
    else:
        if any(r["first"] for r in report["attempts"]):
            report["outcome"] = "reset insufficient"
        return report,None

    report.update(intervention=at,delay=changed-at,outcome="prefix unresolved")
    # Short runs test observability only. They might be outside the required domain.
    prefix = xs[:j]
    a,b = run(prefix),run(prefix,at)
    if not a or not b or a[0]!=b[0] or a[0]!=actual[:j] or a[1]!=path[:j] or b[1]!=other[1][:j]:
        return report,None
    report["prefix"] = dict(length=j,shared=a[0],original=a[1],intervened=b[1])
    report["outcome"] = "unconfirmed generalization"
    side = 1 if path[at-1]>origin else -1
    sign = ">" if side>0 else "<"
    proposal = rewrite(source,site,guard=sign)
    edited = {"product.py":combine(d,name,proposal)}

    def output(files,seq):
        if lab_worker.valid(files,name,seq):
            result = measure(files,name,seq)
            if result.get("ok"):
                return result.get("value")

    support,challenge = False,None
    for index in passed[:4]:
        probe = run(tests[index]["args"][0])
        if not probe or probe[0]!=outputs[index]:
            return report,None
        report["controls"].append(dict(case=index+1,path=probe[1]))
        crossing = next((k+1 for k,v in enumerate(probe[1]) if (v-origin)*side>0),None)
        if crossing:
            if not behavior:
                report["outcome"] = "counterexample to bound"
                return report,None
            control = tests[index]["args"][0]
            retained = output(edited,control)
            report["controls"][-1].update(crossing=crossing,preserved=exact(retained,outputs[index]))
            if not exact(retained,outputs[index]):
                report["outcome"] = "control lost" if retained is not None else "unavailable"
                return report,None
            if challenge is None:
                challenge = control[:crossing]+xs[at:changed]
        support |= any((v-origin)*side<0 for v in probe[1])
    if not support or len(passed)<2:
        return report,None
    if challenge is not None:
        # No new oracle. The transplanted suffix may have no meaning in this context.
        report["challenge"] = dict(xs=challenge,actual=output({"product.py":d["text"]},challenge),
                                   alternative=output(edited,challenge))
    report.update(outcome="try bound",guard=sign,body=version(proposal))
    return report,proposal


def investigate(order,d,name,put,observe,integrate):
    """Short probes are hypotheses. Only a normally screened, permanent edit can survive."""
    job = opportunity(order,d,name)
    if not job:
        return
    refs = []

    def measure(files,entry,xs):
        if len(refs)>=12:
            return {"ok":False}
        reading,ref = observe(files,entry,xs,private=True)
        refs.append(ref)
        return reading

    report,body = experiment(job,d,name,measure,behavior=True)
    ref = put("persistence",dict(base=d["number"],measurements=refs,**report),
              d["candidate"],d["sources"][name],*refs)
    if body:
        trial = integrate(body,"conditional",name,parent=ref)
        put("retest",dict(base=d["number"],proposal=trial["number"],unit=name,
                          added=trial["added"],lost=trial["lost"],kept=trial["selected"]==trial["number"]),
            ref,trial["decision"])
        if trial["selected"]==trial["number"]:
            return True,"",ref
    # Never tell the editor a fabricated expected value for an invented input.
    tests = [r for r in report["attempts"] if r["first"] and r["first"]>r["after"]]
    note = ""
    if tests and report["outcome"]!="unavailable":
        from .instruments import compact
        from .relay import clip
        sample = dict(input=report["xs"],expected=report["required"],actual=report["actual"],
                      variable=report["site"]["state"],initial=report["site"]["initial"],
                      after_updates=report["path"],reset_once=tests[-1])
        note = ("\nPrevious "+name+" (provisional):\n"+clip(d["units"][name],1550)+
                "\nOn a complete public input we separately reset one variable to its initial "
                "value once after iteration 'after'. 'first' is the first changed output "
                "position (both one-based). This intervention is not a rule. Use the original "
                "requirements to decide what must survive or expire. Repair the update, "
                "preserving valid behavior. No example-specific changes. Body only.\n"+
                clip(compact(sample),1250))
    return False,note,ref
