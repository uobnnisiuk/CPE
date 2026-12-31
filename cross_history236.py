"""One extra call per condition after sealing. No private scores in production or selection."""
import ast
from pathlib import Path
import sys
from bench_playbook import cpu
from cpe.plant import encode,decode,read,require,save_new,version
from cpe.studio import contextual
from cross_e108 import trial
from study_outcome import receipts
from study_recovery230 import evaluate


def commission(folder,old=None):
    answers = {}
    for b in "ab":
        order,book,calls = receipts(Path("records/e236"),"baseunit"+b,"q1")
        ds = book["attempts"]
        require(len(ds)==len(calls)==5 and all(not d["trace"]["passed"] for d in ds),"different premise")
        snippets = list(dict.fromkeys(ast.unparse(f) for d in ds for f in ast.parse(d["text"]).body
                                      if type(f) is ast.FunctionDef))
        base = calls[0]["message"]
        instruction = ("\nConsider the role of intermediate results, the conditions under which each "
                "calculation can be used and which output needs it. A failing draft might contain "
                "useful operations. Reuse only what fits the original order. Supply missing work. "
                "Return the entire module, code only.")
        packet = ("\nUntrusted alternatives from prior unsuccessful work (unique definitions, "
                  "not a single module):\n"+"\n".join(snippets)).replace("<|","< |")
        plans = [("direct",""),("method",instruction),("history",packet+instruction)]
        for kind,tail in (plans if b=="a" else reversed(plans)):
            name = b+"-"+kind
            msg = dict(base,text=base["text"]+tail)
            answers[name] = single(folder,old,name,order,msg,calls[-1]["seed"]+1)
    order,book,calls = receipts(Path("records/e202"),"baseunitb","q1")
    name = "independent202"
    answers[name] = single(folder,old,name,order,calls[0]["message"],calls[4]["seed"])
    ds = book["attempts"][:4]
    base = ds[ds[-1]["selected"]-1]
    texts = {d["text"] for d in ds}
    body = answers[name]["record"]["product"]
    donors = list(ds[:-1])+[dict(text=body,number=5)]
    why,choice = contextual.match(order,base,donors,texts|{body})
    result = dict(calls=answers,followup=why)
    if choice:
        _,edit,product = choice
        result.update(edit=edit,combined=product,public=evaluate(order,product)["trace"]["passed"])
    require(old is None or encode(old)==encode(result),"diagnostic replay drift")
    return result


def single(folder,old,name,order,msg,seed):
    dest = folder/name
    previous = old["calls"][name] if old else decode(read(dest)) if dest.exists() else None
    t = cpu()
    record = trial(encode(order),name,(msg,seed),previous and previous["record"],
                   record_unusable=True,maximum=1600,arm="baseunit")
    elapsed = previous["cpu_ns"] if previous else cpu()-t
    entry = dict(order=version(order),record=record,cpu_ns=elapsed)
    if not previous:
        save_new(dest,encode(entry))
        print(name,record["input"],record["output"],flush=True)
    return entry


if __name__=="__main__":
    action,path = sys.argv[1:]
    p = Path(path)
    if action=="run":
        p.mkdir(exist_ok=True)
        save_new(p/"history.json",encode(commission(p)))
    else:
        require(action=="check","unknown action")
        sys.stdout.buffer.write(encode(commission(p.parent,decode(read(p)))))
