"""E176 diagnostic only. Fixed E174 draft, no shipment, no feedback across trials."""
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, save_new
from cpe.studio import branching, instruments
from cpe.studio.work import content
from cpe.studio.workshop import combine
from cross_e108 import trial

SOURCE = Path("examples/e174")
ORDER = "c1727242bbacdfcf8689f4fbb1cb12ac5041cfc93f3e93010e682441dd196da5"
PRODUCT = "24c5d96d19a8549b24b1509e9c23e0a63b915201abdb51cefb4f0e72613be4a7"
TARGET = "light_display"
HEAD = "def light_display(xs):\n"
SEEDS = (77, 79)
MAXIMUM = 1000

# Researcher-supplied hints for this one historical order only.
CORRECTION = """    result = []
    for pane in range(1, 9):
        numerator = 100
        denominator = 1
        for strip in xs:
            first, last, percent = map(int, strip.split())
            if first <= pane <= last:
                numerator *= percent
                denominator *= 100
        result.append((2 * numerator + denominator) // (2 * denominator))
    return result"""


def baseline():
    raw = read(SOURCE/"t1.json")
    prior = decode(read(Path("records/e174/sibling.json")))["t1"]["independent"]["session"]
    text = prior["product"]
    require(digest(raw) == ORDER and digest(text.encode()) == PRODUCT, "changed E174 starting point")
    order = instruments.validate(decode(raw))
    report = instruments.incident(order, text)
    trace = branching.trace(order, report)
    require(encode(report) == encode(prior["public"]) and trace["passed"] == [1,2,4,5,6,7,8],
            "changed public observations")
    return order, dict(text=text, trace=trace, units=branching.files(text, trace["calls"]))


def prompts(order, base):
    msg = branching.instructions(order, plan=dict(route="local", target=TARGET))
    text = msg["text"] + "\nCurrent version:\n" + base["text"]
    hints = {
        "0": "",
        "2": "\nPublic observations (the other seven examples passed):\n" + base["trace"]["issue"][0],
        "3": ("\nDefect in light_display: int(round(transmission * 100)) uses Python's "
              "ties-to-even rounding. On pane 6 the three 50% layers give exactly 12.5%, "
              "so round returns 12 where the order requires 13."),
        "4": ("\nCorrection principle: accumulate the percentage exactly as a ratio of integers "
              "through all covering layers. Round only the final percentage to the nearest "
              "integer, increasing it when the remainder is at least half the denominator."),
        "5": "\nSpecific corrected Python body:\n" + CORRECTION,
    }
    task = ("\nThe signature def light_display(xs): has already been supplied. Complete only "
            "its indented body. Begin with one short # comment stating the cause of the defect, "
            "then write the corrected code. No other definitions. Do not hard-code examples.")
    for stage, hint in hints.items():
        text += hint
        yield stage, dict(msg, start=HEAD, text=(text + task).replace("<|", "< |"))


def compare(folder, saved=None, *, arm=None):
    order, base = baseline()

    def assemble(reply):
        body = reply if reply.lstrip().startswith(HEAD.rstrip()) else HEAD + reply
        return content(combine(base, TARGET, content(body, order)), order)

    stages = {}
    for stage, msg in prompts(order, base):
        if arm and stage not in ("0", "4"):
            continue
        stages[stage] = {}
        for seed in (SEEDS[:1] if arm else SEEDS):
            key = str(seed)
            tag = (arm+"-" if arm else "") + f"t1-{stage}-{seed}"
            path = folder/tag
            old = None
            if saved is not None:
                old = saved["stages"][stage][key]["session"]
                require(type(old) is dict, "missing session")
            elif path.exists():
                old = decode(read(path))
                require(type(old) is dict, "missing checkpoint")
            row = trial(encode(order), tag, (msg, seed), old, maximum=MAXIMUM,
                        assemble=assemble, record_unusable=True, arm=arm)
            if old is None:
                save_new(path, encode(row))
                print(tag, row["output"], flush=True)
            else:
                require(encode(row) == encode(old), "changed support trial")
            call, = [e["details"] for e in row["events"] if e["event"] == "Inference"]
            require(call["maximum"] == MAXIMUM, "reduced generation budget")
            reply = call["response"]["text"].lstrip().removeprefix(HEAD).lstrip()
            comment = reply.splitlines()[0] if reply.startswith("#") else None
            trace = branching.trace(order, row["public"])
            units = branching.files(row["product"], trace["calls"])
            local = (units.keys() == base["units"].keys() and
                     all(units[k] == v for k,v in base["units"].items() if k != TARGET))
            stages[stage][key] = dict(session=row, public=trace["passed"], issue=trace["issue"],
                                      local=local, comment=comment)
    return dict(order=ORDER, product=PRODUCT, before=base["trace"]["passed"], stages=stages)


def check(path, *, arm=None):
    raw = read(path)
    saved = decode(raw)
    require(type(saved) is dict and raw == encode(compare(path.parent, saved, arm=arm)), "support replay")
    return saved


def run(folder):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder/"support.json"
    if not path.exists():
        save_new(path, encode(compare(folder)))
    check(path)


def assess(path, exam, *, arm=None):
    from studio_evidence import snapshot
    from study_movement153 import outcomes
    saved = check(path, arm=arm)
    order, base = baseline()
    name = "t1.exam.json"
    pin = decode(read(SOURCE/"criteria.json"))[name]
    cases = decode(snapshot(exam, {name: pin})[name])

    def count(text):
        passed = outcomes(order, text, cases)
        return len(passed) if passed is not None else None

    return dict(cases=sum(map(len, cases.values())), before=count(base["text"]),
                stages={stage: {key: count(item["session"]["product"]) for key,item in rows.items()}
                        for stage,rows in saved["stages"].items()})


if __name__ == "__main__":
    cmd, raw, *more = sys.argv[1:]
    path = Path(raw)
    if cmd == "run" and not more:
        run(path)
    elif cmd == "check" and not more:
        sys.stdout.buffer.write(encode(check(path)))
    elif cmd == "assess" and len(more) == 1:
        sys.stdout.buffer.write(encode(assess(path, Path(more[0]))))
    else:
        raise SystemExit("run DIR | check SUPPORT.json | assess SUPPORT.json EXAM_DIR")
