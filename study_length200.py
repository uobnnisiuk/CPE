"""Run both adapters on all four fixed E199 models, with no new inference."""
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import bindings, branching, instruments


def compare():
    root = Path("records/e199")
    records = decode(read(root/"fixed.json"))
    results = {}
    require(set(records)=={era+"-"+s for era in ("e193","e196") for s in ("71","83")},"coverage")
    for name,row in records.items():
        order = decode(read(Path("examples")/name.split("-")[0]/"q2.json"))
        model = row["model"]
        before = bindings.render(order,model,lengths=False)
        require((before or "")==row["call"]["product"],"changed earlier assembly")
        after = bindings.render(order,model)
        trial = dict(model=version(model),previous=version(before) if before else None,
                     current=version(after) if after else None)
        if after:
            check = instruments.incident(order,after)
            if before==after:
                require(check==row["call"]["public"],"screen drift")
            trial.update(checked=check["checked"],passed=branching.trace(order,check)["passed"])
        results[name] = trial
    return results


if __name__=="__main__":
    sys.stdout.buffer.write(encode(compare()))
