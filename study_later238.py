"""Score the post-production variants only after their public trials were fixed."""
from pathlib import Path
import sys

from cpe.plant import decode,encode,read,require,version
from study_movement153 import outcomes
from studio_evidence import snapshot
import study_offset238
import study_shared238


def study(exam):
    root = Path("records/e238")
    pins = decode(read(root/"results.json"))["criteria"]
    tests = snapshot(exam,pins)
    report = {}
    for key,label,program in (("q1","offset",study_offset238),("q2","shared",study_shared238)):
        public,order,versions = program.study()
        require(encode(public)==read(root/(label+".json")),"diagnostic drift")
        row = report[key] = {}
        for pin,src in versions.items():
            result = outcomes(order,src,decode(tests[key+".exam.json"]))
            row[pin] = dict(product=version(src),passed=None if result is None else len(result))
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path(sys.argv[1]))))
