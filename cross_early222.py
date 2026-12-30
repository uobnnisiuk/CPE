"""Post-seal diagnostic if neither arm commissioned a check. Never a release."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import branching, instruments
from cross_reference221 import paired
from study_outcome import receipts


def skipped(root):
    for block in "ab":
        conditions = [receipts(root,"base"+style+block,"q1")
                      for style in ("modeltest","informedtest")]
        if any(c["node"]=="properties" for _,_,calls in conditions for c in calls):
            continue
        order,_,calls = conditions[0]
        seed = calls[0]["seed"]
        require(len(order["api"])==2 and order==conditions[1][0]
                and seed==conditions[1][2][0]["seed"],"pairing")
        return order,seed


def diagnostic(root, folder, archive=None):
    selected = skipped(root)
    rows = {}
    if selected:
        order,seed = selected
        models = {}
        for i,a in enumerate(order["api"]):
            name = a["name"]
            prior = None
            if archive is not None:
                prior = archive["models"][name]
                require(type(prior) is dict,"missing calls")
            models[name] = paired(encode(order),i,(("base",seed+i+1),),folder,prior)
        products = {}
        for arm in "AB":
            pieces = [r["base"+str(seed+i+1)+arm] for i,r in enumerate(models.values())]
            if all(test["match"] for r in pieces for test in r["checks"]):
                product = "\n".join(r["spec"] for r in pieces)
                report = instruments.incident(order,product)
                products[arm] = dict(source=product,public=branching.trace(order,report)["passed"])
        rows = dict(seed=seed,models=models,products=products)
    require(archive is None or encode(rows)==encode(archive),"diagnostic drift")
    return rows


def score(root, data, exam):
    from study_movement153 import outcomes
    from studio_evidence import snapshot
    if not data:
        return {}
    order,_ = skipped(root)
    cases = decode(snapshot(exam,decode(read(root/"results.json"))["criteria"])["q1.exam.json"])
    def check(source, o):
        hits = outcomes(o,source,cases)
        return dict(source=version(source),hits=None if hits is None else len(hits))
    return dict(products={k:check(r["source"],order) for k,r in data["products"].items()},
                models={a["name"]:{k:check(r["spec"],dict(order,api=[a]))
                        for k,r in data["models"][a["name"]].items()} for a in order["api"]})


if __name__=="__main__":
    action,root,path,*extra = sys.argv[1:]
    root, dest = Path(root),Path(path)
    if action=="run":
        dest.mkdir(exist_ok=True)
        save_new(dest/"early.json",encode(diagnostic(root,dest)))
    else:
        archive = decode(read(dest))
        require(action in ("check","assess") and type(archive) is dict,"recording")
        result = diagnostic(root,dest.parent,archive)
        if action=="assess":
            result = score(root,result,Path(extra[0]))
        sys.stdout.buffer.write(encode(result))
