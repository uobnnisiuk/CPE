"""Known diagnosis only. Cross the two outputs at the first divergent slot."""
from pathlib import Path
import sys
from cpe.plant import decode, encode, read, require, version
from cpe.studio import branching, construct, instruments, salvage
from cpe.studio.work import content
from cpe.studio.workshop import combine
from study_omit266 import score
from study_outcome import receipts
from studio_evidence import snapshot


def compare(exam=None):
    root = Path("records/e274")
    key, = decode(read(root/"comparison.json"))["keys"]
    order,full,_ = receipts(root,"baseretuneb",key)
    _,partial,_ = receipts(root/"forks"/key,"baseanchorb",key)
    first,second = full["attempts"],partial["attempts"]
    require(first[:2]==second[:2],"different initial materials")
    name,_,[other] = construct.recovered_task(order,first[0],first[:2])
    whole,local = first[2],second[2]
    require(whole["calls"]==local["calls"]==first[1]["calls"]+1
            and local.get("material")==2 and whole["plan"]["target"]=="all"
            and all(salvage.observed(d) for d in (whole,local))
            and local["units"][other]==first[1]["units"][other],"not a two-factor contrast")
    tests = None
    if exam:
        files = snapshot(exam,decode(read(Path("examples/e274/criteria.json"))))
        tests = decode(files[key+".exam.json"])
    result = {}
    for label,peer in (("fresh",whole),("saved",local)):
        units = branching.files(peer["text"],peer["trace"]["calls"])
        require(units==peer["units"],"changed peer")
        for scope,donor in (("whole",whole),("local",local)):
            if peer is donor:
                draft = peer
            else:
                text = content(combine(dict(units=units),name,donor["units"][name]),order)
                check = instruments.incident(order,text)
                trace = branching.trace(order,check)
                parts = branching.files(text,trace["calls"])
                if parts:
                    require(parts=={name:donor["units"][name],other:units[other]},"changed part")
                draft = dict(text=text,trace=trace,units=parts,selected=1)
            if tests:
                data = score(order,dict(attempts=[dict(draft,selected=1)]),tests)["final"]
            else:
                data = dict(article=version(draft["text"]),target=name,peer=other,
                            target_source=donor["sources"][name],peer_source=peer["sources"][other],
                            observed=salvage.observed(draft),passed=draft["trace"]["passed"])
            result[label+"_"+scope] = data
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(compare(*map(Path,sys.argv[1:]))))
