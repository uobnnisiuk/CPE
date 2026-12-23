"""Independent renderer and citation integrity test. No imports from production."""
import json
import sys


def inspect(envelope):
    order = envelope["files"]
    products = envelope["products"]
    rows = json.loads(products["evidence.json"])
    if type(rows) is not list or len(rows) != len(order["sections"]):
        return False
    seen = set()
    body = order["title"]+"\n"
    for i, (q, row) in enumerate(zip(order["sections"], rows, strict=True)):
        matches = [src for src in order["sources"] if src["id"] == row["id"]]
        if len(matches) != 1 or row != {**matches[0], **q} or row["id"] in seen:
            return False
        seen.add(row["id"])
        if "pairs" in order and i % 2 == 0:
            body += "\n◆ "+order["pairs"][i//2]+"\n"
        body += "\n【%s】\n%s\n「%s」\n出典　%s [%s]\n" % (
            q["heading"], q["question"], matches[0]["text"], matches[0]["origin"], row["id"])
    return (body == products["brief.txt"] and envelope["request"] == order["request"]
            and products["evidence.json"] == json.dumps(rows, indent=2, sort_keys=True, ensure_ascii=False)+"\n")


if __name__ == "__main__":
    data = json.load(sys.stdin)
    print(json.dumps(dict(verdict="Pass" if inspect(data) else "Fail", errors=[],
                          checked=["brief.txt", "evidence.json"])))
