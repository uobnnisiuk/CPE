"""Exercise the whole job and compare identical releases to separate requests."""
from pathlib import Path
import sys

from cpe.plant import decode, read
from order_trials import Case, run

BEFORE = "c7e83478df3a56249081e2b437f7b56938c88177"
AFTER = "74b1a8e38da36f5fbdcf450d2ce58fb38a467ecd"
INITIAL = "262c974b73d62f274adb3127217fdbfcef985344"
DATA = Path("examples/e15")
PARTS = {"detail": "差異表", "list": "要確認一覧", "report": "概況報告"}
REPEAT = ("freight", "clinic")


def schedule(revision=AFTER):
    jobs = decode(read(DATA/"orders.json"))
    for arm, ref in (("old", BEFORE), ("new", revision)):
        for name in ("freight", "clinic", "press", "stream"):
            yield Case(arm+"-"+name, DATA/(name+".zip"), jobs[name], ref)
    for cycle in range(4):
        for name in REPEAT:
            path = DATA/(name+".zip")
            request = jobs[name]
            head = request.partition("の計画実績を照合し、")[0]
            for group in (("all", "split") if cycle % 2 else ("split", "all")):
                key = f"{name}-{cycle}-"
                if group == "all":
                    yield Case(key+"all", path, request, revision)
                else:
                    for k, label in PARTS.items():
                        part = head + "の計画実績を照合し、" + label + "を作成してください。"
                        yield Case(key+k, path, part, revision)


if __name__ == "__main__":
    run(Path(sys.argv[1]), schedule())
