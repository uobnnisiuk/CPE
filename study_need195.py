"""Join locked selections to measured downstream calls and recheck their effects offline."""
import sys
from pathlib import Path

from cpe.plant import decode, encode, read, require, version
from cross_demand194 import opportunities, instruction, decision, trial
from study_demand194 import score


def report(selection, private):
    root = Path("records/e194")
    base = decode(read(root/"sessions.json"))
    other = decode(read(root/"titles.json"))
    # Compute each possible response once, without using a grade to select it.
    banks = {}
    out = {}
    for key,order,seed,problem,source in opportunities():
        a,b,s = base[key],other[key],selection[key]
        require(a["method"]=="dependency","missing branch")
        bank = banks[key] = {}
        for label,method,data in [("plain",None,a["plain"]),("read","dependency",a["read"]),
                                  ("branches","branches",b["branches"])]:
            message = instruction(order,problem,source,method)
            trial(encode(order),key+"-"+label,(message,seed),data,
                  maximum=260,arm="baseunit",record_unusable=True)
            bank[method] = data,decision(problem,data["product"])
        pick = {k:(s[k]["method"],s[k]["call"]) for k in ("function","reverse","query")}
        pick["title"] = a["method"],a["lookup"]
        rev = b["selection"]["method"]
        pick["title_reverse"] = None if rev=="none" else rev,b["reverse"]
        rows = out[key] = {}
        for mode,(chosen,request) in pick.items():
            data,response = bank[chosen]
            rows[mode] = dict(chosen=chosen,decision=response,decision_call=version(data),
                              selection_call=version(request),
                              **{k:data[k]+request[k] for k in ("input","output","wall_ns")})
    require(out.keys()==selection.keys(),"cohort drift")
    for left,right in [(None,"dependency"),("branches","branches")]:
        results = score({k:dict(plain_decision=v[left][1],read_decision=v[right][1])
                         for k,v in banks.items()},private)
        for key,rows in out.items():
            for row in rows.values():
                if row["chosen"] in (left,right):
                    row["effect"] = results[key]["plain" if row["chosen"]==left else "read"]
    return out


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(decode(read(Path(sys.argv[1]))),Path(sys.argv[2]))))
