"""Mix fixed controls into a blind evaluation and recover the original ballots.

Run prepare after blind.json is final. Give each reviewer only panel.json.
Run split after both reviewers return their panel and metrics files.
The private folder holds evaluation files. The matching examples directory
supplies the pinned orders, calibration.json and criteria.json. No files are
overwritten and the official seal remains a separate step.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path("private/e134")
SOURCE = Path("examples/e134")
AXES = {"correct", "coverage", "explanation", "useful"}
TAGS = ("a", "b")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode()


def load(path, expected=None):
    def unique(pairs):
        data = dict(pairs)
        require(len(data) == len(pairs), f"Duplicate key in {path.name}")
        return data

    require(path.is_file() and not path.is_symlink(), f"Missing or unsafe {path.name}")
    raw = path.read_bytes()
    if expected is not None:
        require(sha256(raw).hexdigest() == expected, f"Changed {path.name}")
    if path.suffix == ".md":
        return raw.decode()
    return json.loads(raw.decode(), object_pairs_hook=unique)


def publish(outputs):
    """Validate and stage the whole batch before installing any new file."""
    for name in outputs:
        require(not os.path.lexists(ROOT / name), f"Refusing to replace {name}")
    with TemporaryDirectory(dir=ROOT) as folder:
        for name, rows in outputs.items():
            (Path(folder) / name).write_bytes(encode(rows))
        for name in outputs:
            os.link(Path(folder) / name, ROOT / name)


def mix():
    calibration = load(SOURCE / "calibration.json")
    pins = load(SOURCE / "criteria.json")
    controls = load(ROOT / "controls.json", calibration["controls"])
    keys = {"e154":{"z1","z2"}, "e156":{"b1","b2"}, "e161":{"h1","h2"}, "e164":{"m1","m2"}, "e167":{"a1","a2","a3"}, "e171":{"a1","a2"}, "e173":{"b1","b2"}, "e175":{"d1","d2"}}.get(SOURCE.name, {"v1","v2","v3"})
    require(controls.keys() == calibration["tasks"].keys() == keys, "Control coverage")
    panel, references, originals = {}, {}, {}

    def insert(packet):
        # Every entry gets the same content-based opaque ID. Sorting these
        # hashes interleaves packets and permits an exact replay without a key file.
        code = sha256(encode(packet)).hexdigest()
        require(panel.setdefault(code, packet) == packet, "Panel ID collision")
        return code

    templates = []
    for key in sorted(keys):
        task = calibration["tasks"][key]
        pair = controls[key]
        check = [v for k, v in task.items() if k in ("author_content_check", "author_numeric_check")]
        require(check == [["Pass", "Fail"]] and type(pair) is list and len(pair) == 2
                and all(type(text) is str and text.strip() for text in pair), "Control pair")
        exam = key + ".exam.md"
        template = dict(input=load(SOURCE / (key + ".json"), task["sha256"]),
                        rubric=load(ROOT / "exam" / exam, pins[exam]))
        templates.append(template)
        references[key] = [insert(dict(template, product=text)) for text in pair]
    require(len(panel) == 2*len(keys), "Duplicate control")

    blind = load(ROOT / "blind.json")
    require(type(blind) is dict, "Blind packet mapping")
    for original, packet in blind.items():
        require(type(packet) is dict and packet.keys() == {"input", "product", "rubric"}
                and type(packet["product"]) is str
                and dict(input=packet["input"], rubric=packet["rubric"]) in templates,
                "Unrecognized blind packet")
        originals[original] = insert(packet)
    return panel, originals, references


def split(panel, originals, references):
    require(load(ROOT / "panel.json") == panel, "Panel changed since preparation")
    outputs = {}
    results = {key: [dict(expected=True), dict(expected=False)] for key in references}
    scores = {}
    for tag in TAGS:
        votes = load(ROOT / f"panel-{tag}.json")
        axes = load(ROOT / f"metrics-{tag}.json")
        require(type(votes) is dict and type(axes) is dict
                and votes.keys() == axes.keys() == panel.keys(), f"Incomplete ballot {tag}")
        for row in votes.values():
            require(type(row) is dict and row.keys() == {"accept", "reason"}
                    and type(row["accept"]) is bool and type(row["reason"]) is str
                    and row["reason"].strip(), f"Invalid opinion {tag}")
        for row in axes.values():
            require(type(row) is dict and row.keys() == AXES
                    and all(type(v) is bool for v in row.values()), f"Invalid metrics {tag}")
        outputs[f"review-{tag}.json"] = {old: votes[code] for old, code in originals.items()}
        outputs[f"axes-{tag}.json"] = {old: axes[code] for old, code in originals.items()}
        false_accept = false_reject = 0
        for key, codes in references.items():
            for row, code in zip(results[key], codes):
                accepted = votes[code]["accept"]
                row[tag] = dict(accept=accepted, **axes[code])
                false_accept += accepted and not row["expected"]
                false_reject += not accepted and row["expected"]
        scores[tag] = dict(matched=sum(map(len, references.values())) - false_accept - false_reject,
                           false_accept=false_accept, false_reject=false_reject)
    outputs["calibration-results.json"] = dict(controls=results, scores=scores)
    return outputs


def main():
    global ROOT, SOURCE
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--era",choices=("e134","e154","e156","e161","e164","e167","e171","e173","e175"),default="e134")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare", help="Create panel.json for both reviewers.",
                        description="Mix blind.json with controls.json and pinned exams. Write panel.json "
                        "as {opaque ID: {input, product, rubric}}. Identical packets share one ID.")
    commands.add_parser("split", help="Validate ballots and write official reviews and control scores.",
                        description="For each tag a and b, supply panel-TAG.json as {opaque ID: "
                        "{accept: bool, reason: nonblank string}} and metrics-TAG.json as {opaque ID: "
                        "{correct: bool, coverage: bool, explanation: bool, useful: bool}}. "
                        "Both must cover all of panel.json. Writes review-TAG.json and axes-TAG.json "
                        "under the original blind IDs, plus calibration-results.json for controls only.")
    verify = commands.add_parser("check", help="Rebuild panel and verify ballots and calibration.")
    verify.add_argument("path", type=Path)
    args = parser.parse_args()
    SOURCE = Path("examples")/args.era
    ROOT = Path("private")/args.era
    if args.command == "check":
        ROOT = args.path
    try:
        panel, originals, references = mix()
        if args.command == "prepare":
            publish({"panel.json": panel})
        else:
            outputs = split(panel, originals, references)
            if args.command == "split":
                publish(outputs)
            else:
                for name, value in outputs.items():
                    require(load(ROOT / name) == value, f"changed {name}")
                print(encode(outputs["calibration-results.json"]).decode(), end="")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
        parser.error(str(err))


if __name__ == "__main__":
    main()
