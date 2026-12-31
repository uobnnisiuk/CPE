"""Known opportunities only. Reuse receipts with identical requests or stop at the first gap."""
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

from cpe.plant import decode,digest,encode,read,require,version
from cpe.studio import runtime
from study_preservation229 import Playback,describe,receipts,replay,sha


class Missing(RuntimeError):
    pass


def record(root,key,b,style="reframe",*,controls=("unit","alone","reclaim")):
    target = "base"+style+b
    meta = decode(read(root/"results.json"))
    candidates,products = {},{}
    for other in controls:
        mode = "base"+other+b
        if mode not in meta["arms"]:
            continue
        path = root/(mode+".zip")
        require(digest(read(path))==meta["archives"][mode],"archive drift")
        with ZipFile(path) as z:
            source = z.read(key+"/input.json")
            obj = decode(z.read(key+"/runs/job/objective.json"))
        require(obj["limits"]==runtime.allocation(target) and
                obj["installation"]==runtime.adapter(target).profile and
                obj["seed"]==runtime.OPERATING[target][2],"different production conditions")
        if candidates:
            require(raw==source,"different order")
        raw = source
        _,book,calls = receipts(root,mode,key)
        candidates[mode] = calls
        products[mode] = sha(book["current"])

    # Only expose calls by exact key. Outcomes and terminal products have no role.
    chosen,sources = [],[]
    original = Playback.complete
    def select(self,role,node,message,maximum):
        i = len(chosen)
        for mode,events in candidates.items():
            if i>=len(events):
                continue
            c = events[i]
            if (c["message"],c["node"],c["seed"],c["maximum"],c["state"]) == (
                    message,node,self.seed+i,maximum,"ok"):
                sources.append(mode)
                chosen.append(c)
                self.model.rows[:] = [c]
                return original(self,role,node,message,maximum)
        raise Missing(version(message),message.get("start"))

    with patch.object(Playback,"complete",select):
        try:
            book,trace = replay(raw,target,chosen)
        except Missing as gap:
            return dict(sources=sources,missing=gap.args[0],slot=len(chosen)+1,
                        **(dict(header=gap.args[1]) if style!="reframe" else {}))
    # Independently rerun the ordinary unpatched transcript with its full binding checks.
    other,repeat = replay(raw,target,chosen)
    require(other==book and trace==repeat,"different replay")
    terminal = describe(book)
    views = [n["value"] for n in book["trial_graph"]["nodes"].values() if n["kind"]=="viewpoint"]
    same = [m for m,p in products.items() if p==terminal["product"]]
    return dict(sources=sources,terminal=terminal,trace=trace,
                views=sorted(views,key=lambda v:v["slot"]),same=same,
                same_dispatch=[m for m in same if meta["arms"][m][key]["file"]])


if __name__=="__main__":
    rows = {era+"/"+key+"/"+b:record(Path("records")/era,key,b)
            for era,key in [("e224","q1"),("e234","q1"),("e238","q1"),("e238","q2"),("e239","q1")]
            for b in "ab"}
    sys.stdout.buffer.write(encode(rows))
