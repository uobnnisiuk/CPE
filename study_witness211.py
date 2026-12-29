"""Known-order differential diagnosis. No external advice, private grades or new inference."""
from itertools import batched, islice, product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import bridge, instruments, linked_worker, links, projection, workshop
from cpe.studio.work import content
from study_relations205 import material, selected


def choices(order, draft, job):
    edit = projection.match(job, alternatives=True)
    if not edit or edit["ties"] != 2:
        return []
    proposals = []
    for expr in edit["alternatives"]:
        body = projection.render(dict(edit,emit=expr))
        text = content(workshop.combine(draft,job["target"],body),order)
        if instruments.incident(order,text)["verdict"] != "Pass":
            return []
        proposals.append(text)
    return proposals


def probes(job, alphabet):
    # Domain checked separately for the known order. No assumption about arbitrary lists.
    longest = max(len(e["xs"]) for e in job["examples"])
    for n in range(1,longest+1):
        for xs in product(alphabet,repeat=n):
            yield list(xs)


def compare(job, proposals, alphabet, budget=128):
    names = [job["provider"],job["target"]]
    history, target = names
    report = dict(values=alphabet,completed=0,batches=0,witness=None,status="hold")
    if len(proposals)!=2 or len(alphabet)!=2:
        return report
    for batch in batched(islice(probes(job,alphabet),budget),8):
        request = dict(names=names,probes=list(batch))
        a,b = [linked_worker.sample(text,request) for text in proposals]
        report["batches"] += 1
        if not a or not b or len(a)!=len(batch) or len(b)!=len(batch):
            return dict(report,status="incomplete")
        report["completed"] += len(batch)
        for xs,left,right in zip(batch,a,b,strict=True):
            if encode(left[history])!=encode(right[history]):
                return dict(report,status="different supplies")
            if encode(left[target])!=encode(right[target]):
                sample = {"xs":xs,history:left[history],target:dict(A=left[target],B=right[target])}
                return dict(report,status="disagreement",witness=sample)
    return report


def discover(order, book):
    for end in range(1,len(book)):
        draft = selected(book[:end])
        job = bridge.opportunity(order,draft)
        if job:
            break
    else:
        return dict(status="no provider")
    proposals = choices(order,draft,job)
    if not proposals:
        return dict(status="no public pair")
    values = list(dict.fromkeys(x for ex in job["examples"] for x in ex["xs"]))
    pairs = dict(first=values[:2],lowest=sorted(values)[:2],
                 smallest=sorted(values,key=lambda x:(abs(x),-x))[:2])
    tests = {k:compare(job,proposals,v) for k,v in pairs.items()}
    return dict(status="tested",parent=draft["number"],base=version(draft["text"]),
                target=job["target"],provider=job["provider"],pair=proposals,observations=tests)


def historical(order, result, book, archive):
    """Only apply an archived choice if the whole message matches, including both programs."""
    found = {}
    if result["status"] != "tested":
        return found
    target = result["target"]
    for reverse in (False,True):
        a,b = result["pair"][::-1] if reverse else result["pair"]
        lead = ("Choose which implementation to use for this order. Both A and B meet "
                "the supplied examples. Decide by the original requirements. If neither "
                "is justified, choose hold. Return JSON key choice only. Order data:\n"+
                instruments.compact(order)+"\nA:\n"+a+"\nB:\n"+b)
        messages = {"source":lead}
        for name,row in result["observations"].items():
            sample = row["witness"]
            if sample:
                if reverse:
                    columns = sample[target]
                    sample = {**sample,target:dict(A=columns["B"],B=columns["A"])}
                messages[name] = lead+"\nObserved executions, not expected answers:\n"+instruments.compact(sample)
        products = dict(A=a,B=b,hold=book[result["parent"]-1]["text"])
        schema = links.format_object(dict(choice=dict(type="string",enum=list(products))))
        for key,trial in archive.items():
            call = trial["call"]
            req, = [e["details"] for e in call["events"] if e["event"]=="Inference"]
            for name,prompt in messages.items():
                if req["message"] != dict(format="json",text=prompt,schema=schema):
                    continue
                vote = links.read_reply(req["response"]["text"],["choice"])["choice"]
                require(call["product"]==products[vote],"changed selection")
                found[key] = dict(source=name,seed=req["seed"],reversed=reverse,choice=vote,
                                  selected=version(call["product"]),message=version(req["message"]))
    return found


def run():
    traces = [material(205,"q3",suffix,None) for suffix in ("a","b")]
    require(traces[0][0]==traces[1][0]==decode(read(Path("examples/e205/q3.json"))),"order mismatch")
    reports = [discover(order,book) for order,book in traces]
    # Read archived prompts and choices only once all probes and observations have been fixed.
    archive = decode(read(Path("records/e208/dispute.json")))
    return {suffix:dict(row,matched=historical(order,row,book,archive))
            for suffix,row,(order,book) in zip(("a","b"),reports,traces,strict=True)}


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run()))
