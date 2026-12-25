"""Pre-production reachability check. No probe text is passed to the studio."""
from pathlib import Path
import sys
from cpe.plant import decode,digest,encode,read,require
from cpe.studio import inspection,instruments
from exam_studio import evaluate


def check(source,controls):
    raw, samples = read(source), read(controls)
    order = instruments.validate(decode(raw))
    batch = decode(samples)
    require(order["kind"] in ("writing","argument") and type(batch) is list and len(batch)==3
            and all(type(x) is str for x in batch) and len(set(batch))==3,"calibration scope")
    rows = [[fn(order,product)["verdict"] for fn in (instruments.incident,inspection.inspect,evaluate)]
            for product in batch]
    require(rows==[["Pass","Pass","Review"]]*2+[["Fail"]*3],"inaccessible fixture")
    return dict(source=digest(raw),controls=digest(samples),verdicts=rows)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(check(*map(Path,sys.argv[1:]))))
