"""Archive-only decisions. No inference, substituted grades or delivery."""
from pathlib import Path
import sys
from unittest.mock import patch
from cpe.plant import decode,encode,read,require,version
from cpe.studio import branching,composition,construct,reframe,workshop
from cpe.studio.comparison import ANALOGY, EXAMPLE
from cpe.studio.work import content
from cross_method244 import opportunities,selection
from study_outcome import receipts
from study_routes240 import record


def value_only(root,q,b):
    """Disable attachment only. Reuse exact same-slot calls or return the gap."""
    def plain(order,base,name,history,msg,style,variant):
        return dict(active=base["number"],target=name,condition="plain",reason="replay only"),msg
    with patch.object(reframe,"consult",plain):
        return record(root,q,b,"selective",controls=("reclaim",))


def study():
    data = decode(read(Path("records/e244/trials.json")))
    require(data["variant"]==EXAMPLE,"unbound selected variant")
    out = {}
    for key,order,draft,target,call,original in [*opportunities(),*selection()]:
        era,q,mode = key.split("-")
        root = Path("records")/era
        old,book,_ = receipts(root,mode,q)
        require(old==order,"order mismatch")
        history = book["attempts"][:original["number"]-1]
        require(history[-1]["selected"]==draft["number"],"different active version")
        draft["units"] = branching.files(draft["text"],draft["trace"]["calls"])
        choices = out[key] = dict(automatic=bool(composition.confirmed(order,draft,target)))
        msg = branching.instructions(order,plan=dict(route="local",target=target))
        msg["start"] = "def "+target+"(xs):\n"
        msg["text"] += "\nOnly the function body remains to be completed. No other definitions."
        for style in ANALOGY:
            decision,_ = reframe.consult(order,draft,target,history,msg,style,EXAMPLE)
            choices[style] = decision
    # Known historical positive control for direct value reuse under an earlier policy.
    order,book,_ = receipts(Path("records/e213"),"baseadapta","q1")
    steps = []
    for draft in book["attempts"]:
        task = construct.frontier(order,draft)
        if not task:
            continue
        result = composition.confirmed(order,draft,task[0])
        if result:
            edit,body = result
            draft["units"] = branching.files(draft["text"],draft["trace"]["calls"])
            text = content(workshop.combine(draft,task[0],body),order)
            steps.append(dict(step=draft["number"],edit=edit,product=version(text),
                              matches_dispatch=book["current"]==text))
    return dict(decisions=out,value=steps)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
