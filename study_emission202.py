"""Same measurements as E200 for the per-event channel contract."""
from pathlib import Path
import sys

from cpe.plant import encode
from cpe.studio import emission
from study_fold200 import binding, baseline


def report(root):
    def bind(*args):
        return binding(*args,adapter=emission)
    return baseline.report(root,styles=("unit","emit"),
                           modes=["baseunita","baseemita","baseemitb","baseunitb"],
                           keys=["q1","q2"],pairs=(("unit","emit"),),bind=bind)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(Path(sys.argv[1]))))
