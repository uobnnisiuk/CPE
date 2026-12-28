"""Historical decision replay. Change only the field length limit, no new draft."""
from pathlib import Path
import sys
from unittest.mock import patch

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import compose, use
from study_outcome import receipts


def study(root):
    pin = decode(read(root/"results.json"))
    require(digest(read(root/"readback.zip")) == pin["archives"]["readback"], "archive")
    rows = {}
    clean = compose.clean
    for key, record in pin["arms"]["readback"].items():
        order, material, calls = receipts(root, "readback", key)
        item = material["attempts"][0]
        decision, = [c for c in calls if c["node"] == "use"]
        grade = record["grades"]["first"]
        require(digest(item["text"].encode()) == grade["product"], "version")

        def infer(node, role, message, maximum):
            require((node, role, message, maximum) ==
                    ("use", "L1", decision["message"], decision["maximum"]), "decision context")
            return decision["response"]["text"]

        row = dict(first=grade["passed"], limited=decision["response"]["limit"],
                   lengths={k: len(v) for k,v in decode(decision["response"]["text"].encode()).items()})
        for bound in (700, 1200):
            with patch.object(compose, "clean", lambda s,n: clean(s, bound if n==700 else n)):
                result = use.readback(order, item, infer)
            row[str(bound)] = result and dict(action=result["action"], grounded=result["grounded"],
                                             finding=result["comparison"]["finding"])
        rows[key] = row
    return rows


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(study(Path("records/e175"))))
