"""Public timing only. Dedupe opportunities by the exact available receipts."""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read,require,version
from cpe.studio import reframe
from study_outcome import receipts


def study():
    rows,orders,seen = {},set(),set()
    runs = 0
    for era in ("e251","e253","e255","e257"):
        root = Path("records")/era
        for mode,group in decode(read(root/"duties.json")).items():
            for key,entry in group.items():
                roles = entry["roles"]
                if not roles:
                    continue
                runs += 1
                order,book,calls = receipts(root,mode,key)
                ready,attempts = {},{}
                for r in roles:
                    k,i = r["target"],r["slot"]
                    c = calls[i-1]
                    require(c["node"]=="piece" and version(c["message"])==r["message"],"wrong role")
                    for source,s in ready.items():
                        require(k!=source,"repurchased public success")
                        prefix = [version([v["message"],v["maximum"],v["seed"],v["device"],
                                           v["response"]["text"]]) for v in calls[:i-1]]
                        sample = version([era,key,prefix,r["message"],c["seed"],c["maximum"]])
                        label = "/".join([era,key,mode,str(i)])
                        rows[label] = dict(supplier=source,supplied=s,target=k,prior=attempts.get(k),
                            slot=i,remaining_including_slot=6-i,seed=c["seed"],maximum=c["maximum"],
                            clash=reframe.insufficiency(order,source,k),key=sample,
                            observed_after=r["public"])
                        orders.add((era,key))
                        seen.add(sample)
                    attempts[k] = dict(slot=i,passed=r["public"])
                    if r["complete"]:
                        ready[k] = i
    return dict(duty_runs=runs,opportunities=rows,unique=len(seen),orders=len(orders))


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
