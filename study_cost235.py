"""Time only static comparison in the two historical arms, sharing identical prefixes."""
from collections import Counter
from pathlib import Path
from time import process_time_ns
from unittest.mock import patch

from cpe.plant import encode, read, require
from cpe.studio import contextual
import study_context235 as replay


def profile():
    counts = {mode:Counter() for mode in ("immediate","contextual")}
    run,match = replay.run,contextual.match
    def timed(raw,old,calls,mode):
        work = Counter()
        def metered(*args):
            start = process_time_ns()
            result = match(*args)
            work.update(cpu_ns=process_time_ns()-start,scans=1)
            return result
        with patch.object(contextual,"match",metered):
            book,r = run(raw,old,calls,mode)
        if mode.startswith("basecontextual"):
            if any(o["decision"]=="defer" for o in r["opportunities"]):
                counts["contextual"].update(work)
            elif getattr(contextual.defer,"return_value",None) is False:
                counts["immediate"].update(work)
            else:
                for c in counts.values():
                    c.update(work)
        return book,r

    with patch.object(replay,"run",timed):
        report,_ = replay.study()
    require(read(Path("records/e235/known.json"))==encode(report),"different observations")
    for arm,c in counts.items():
        require(c["scans"]==report["totals"][arm]["scans"],"different scan count")
    return counts


if __name__=="__main__":
    print(encode(profile()).decode(),end="")
