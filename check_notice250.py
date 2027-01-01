"""Audit recorded process observations. Never select among repeated outcomes."""
from pathlib import Path

from cpe.plant import Halt,decode,digest,read,require,version
from cpe.studio.work import content
from cross_notice250 import inference


def check():
    root = Path("records/e250")
    data = decode(read(root/"notice.json"))
    observed = decode(read(root/"observe.json"))
    require(observed["receipts"]==version(data) and observed["pairs"].keys()==data["pairs"].keys()
            and observed["wall_ns"]>0 and observed["cpu_ns"]>0,"seal")
    for name,pair in data["pairs"].items():
        order = decode(read(Path("examples/e249")/(name.split("-")[0]+".json")))
        group = observed["pairs"][name]
        require(group.keys()=={"notice","plain"},"unpaired calls")
        for key,call in (("notice",pair["notice"]["call"]),("plain",inference(pair["plain"]))):
            row = group[key]
            try:
                text = content(call["response"]["text"],order)
            except Halt as exc:
                require(row==dict(issue=str(exc),reports=[]),"invalid source")
                continue
            reports = row["reports"]
            require(row["sha256"]==digest(text.encode()) and len(reports)==8 and
                    row["distinct"]==len(set(map(version,reports))),"missing observations")
            require(all(r["verdict"]=="Fail" and 0<=r["checked"]<=8 for r in reports),
                    "different public claim")
            if key=="notice":
                require(all(r==pair["notice"]["public"] for r in reports),"different pinned result")


if __name__=="__main__":
    check()
