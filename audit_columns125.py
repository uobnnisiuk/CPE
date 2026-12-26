"""Post-production only. Compare selected SQL expressions against empirical responses.

The parsed SQL is not executed by SQLGlot. Warm its imports with public, fixed
syntax, then parse generated programs only after entering the existing worker
boundary. Inputs come from reviewed archives, never a model or remote service.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

WHEEL = "fe974bf4560d68a748c2defe14eba2873af6308a16fb43aa482d7539d86ae502"


def isolated():
    from hashlib import sha256
    wheel = Path(sys.argv[2])
    if not sys.flags.isolated or sha256(wheel.read_bytes()).hexdigest()!=WHEEL:
        raise RuntimeError("incorrect interpreter or distribution")
    sys.path.insert(0,str(wheel))
    from sqlglot import exp, parse_one
    from sqlglot.lineage import lineage
    sys.path.insert(0,str(Path(__file__).resolve().parent/"cpe/generative"))
    from worker import isolate

    def inspect(query, schema):
        stmt = parse_one(query,dialect="sqlite")
        roots = lineage(None,stmt,schema=schema,dialect="sqlite")
        if len(roots)!=len(stmt.selects):
            return None
        rows = []
        for col,root in zip(stmt.selects,roots.values(),strict=True):
            expression = col.unalias()
            tables = sorted(n.name for n in root.walk() if isinstance(n.expression,exp.Table))
            rows.append(dict(expression=expression.sql(dialect="sqlite"),
                             literal=isinstance(expression,exp.Literal),leaves=tables))
        return rows

    inspect("SELECT 'label' AS a, SUM(ABS(t.x)) AS s FROM t",{"t":{"x":"INTEGER"}})
    # Importing the pinned wheel from zip alone can exceed the parser's CPU
    # allowance. Fork the preloaded single-threaded interpreter before reading
    # any input. Only the worker receives the query, with the original sandbox
    # and CPU cap. The outer timeout still includes the trusted initialization.
    worker = os.fork()
    if worker:
        _,status = os.waitpid(worker,0)
        os._exit(0 if status==0 else 1)
    raw = sys.stdin.buffer.read(500000)
    isolate()
    results = {}
    for key,item in json.loads(raw).items():
        try:
            results[key] = inspect(item["query"],item["schema"])
        except Exception:
            results[key] = None
    os.write(1,json.dumps(results,allow_nan=False).encode())
    os._exit(0)


def study(era, wheel):
    from zipfile import ZipFile
    from cpe.plant import decode, read, require, digest, version
    from cpe.studio import modeling, tables
    from cpe.studio.lineage import Lineage
    from study_workshop import ordered
    root = Path("records")/era
    metadata = decode(read(root/"results.json"))
    mode = "carry" if era=="e124" else "recompose" if era=="e128" else "composefacts"
    inputs,details = {},{}
    archive = root/(mode+".zip")
    require(digest(read(archive))==metadata["archives"][mode],"archive")
    with ZipFile(archive) as z:
        for key in sorted(metadata["arms"][mode]):
            order = decode(z.read(key+"/input.json"))
            m = decode(z.read(key+"/runs/job/g3.json"))["material"]
            if not m:
                continue
            graph = Lineage(**m["trial_graph"])
            graph.check()
            for node in ordered(graph):
                if node["kind"]!="table-trial":
                    continue
                event = node["value"]
                a = event["entry"]["data"]
                r = a["result"]
                if a["method"]!="sql" or r["status"]!="sensitive":
                    continue
                view = modeling.attachment_view(order)
                require(event["g1"]==version(order) and event["stable"],"unbound or unstable")
                require(tables.retrieve(view,event["entry"],version(a))==r,"invalid measurement")
                # Also run the old receipt through the new isolated engine. Demand
                # identical old fields before associating any new observations.
                now = tables.run(view,"sql",a["program"])
                require(version({k:now[k] for k in r})==version(r) and "projections" in now,"drift")
                schema = {t:{c:"INTEGER" if x=="int" else "TEXT" for c,x in
                             zip(tab["columns"],tab["types"],strict=True)}
                          for t,tab in tables.catalog(view).items()}
                token = version(node)
                inputs[token] = dict(query=a["program"],schema=schema)
                details[token] = dict(key=key, labels=now["columns"],responses=now["projections"])
    if inputs:
        with TemporaryDirectory() as cwd:
            run = subprocess.run([sys.executable,"-IBS",Path(__file__).resolve(),"child",wheel.resolve()],
                            input=json.dumps(inputs).encode(),cwd=cwd,env={},capture_output=True,
                            check=True,timeout=6)
        data = decode(run.stdout)
        require(data.keys()==details.keys(),"missing query")
        for key,row in details.items():
            fields = data[key]
            row["expressions"] = fields if fields and len(fields)==len(row["labels"]) else None
    return dict(engine="SQLGlot 30.41.0",wheel=WHEEL,orders=details)


if __name__=="__main__":
    if sys.argv[1]=="child":
        isolated()
    else:
        from cpe.plant import encode, require
        require(sys.argv[1] in ("e124","e125","e126","e127","e128"),"cohort")
        sys.stdout.buffer.write(encode(study(sys.argv[1],Path(sys.argv[2]))))
