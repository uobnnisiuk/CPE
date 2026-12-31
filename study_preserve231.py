"""Replay past successful calls under new controls. Reject any unmatched prefix."""
from pathlib import Path
import sys
from cpe.plant import decode,encode,read,require,version
from study_outcome import receipts
from study_preservation229 import replay


def study():
    found = {}
    for key,record in decode(read(Path("records/e231/visibility.json")))["rows"].items():
        if not record["old_delivered"]:
            continue
        era,arm,q = key.split("/")
        root = Path("records")/era
        order,old,calls = receipts(root,arm,q)
        info = decode(read(root/"results.json"))["arms"][arm][q]
        shipped = read(root/"products"/arm/q/"runs/dispatch"/info["file"])
        require(old["current"].encode()==shipped,"dispatch mismatch")
        for style in ("watch","refocus"):
            mode = "base"+style+arm[-1]
            b,r = replay(encode(order),mode,calls)
            require(not r["omitted"] and b["current"].encode()==shipped
                    and r["status"]=="Review","changed completion")
            r.update(product=version(b["current"]),old_tools=info["usage"]["tools"])
            found[key+"/"+mode] = r
    return found


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study()))
