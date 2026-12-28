"""Isolated post-diagnosis comparison on one historical product. No intake or release."""
from pathlib import Path
import sys

from cpe.plant import encode, save_new
from cross_capacity176 import assess, check, compare

ARMS = ("baseunit", "midunit", "largeunit")


def repeat(folder):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    for arm in ARMS:
        target = folder/(arm+".json")
        if not target.exists():
            save_new(target, encode(compare(folder, arm=arm)))
        check(target, arm=arm)


if __name__ == "__main__":
    action, path, *rest = sys.argv[1:]
    directory = Path(path)
    if action == "run" and not rest:
        repeat(directory)
    elif action == "assess" and len(rest)==1:
        sys.stdout.buffer.write(encode({
            arm:assess(directory/(arm+".json"), Path(rest[0]), arm=arm) for arm in ARMS}))
    else:
        raise SystemExit("run DIR | assess DIR EXAM_DIR")
