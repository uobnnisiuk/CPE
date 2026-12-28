"""After sealing only. Separate contract-level obstacles from the observed algorithms."""
from pathlib import Path
import sys
from textwrap import dedent

from cpe.plant import decode, digest, encode, read, require
from cpe.studio import branching, instruments
from study_outcome import receipts


def compatibility(text):
    # Both definitions on these two drafts are identical, with no free local.
    a = text.index("    def parse_report(r):")
    b = text.index("    reports = [parse_report(r) for r in xs]", a)
    helper = text[a:b]
    require(text.count(helper)==2 and text.count("parse_report(r)")==4 and
            helper.strip().splitlines()[1].strip()=="parts = r.split()", "different parser")
    shared = dedent(helper).replace("parse_report(r)", "part_1(xs)").replace("r.split()", "xs.split()")
    lifted = shared + text.replace(helper, "").replace("parse_report(r)", "part_1(r)")
    yield "lift", lifted
    if "del b_reports[j]" in lifted:
        # In these loops j is an existing index. The popped value is discarded.
        yield "lift_and_pop", lifted.replace("del b_reports[j]", "b_reports.pop(j)")


def study():
    root = Path("records/e176")
    output = {}
    for size in ("base","mid","large"):
        whole = receipts(root, size+"whole", "k2")
        unit = receipts(root, size+"unit", "k2")
        require(whole[0]==unit[0], "different order")
        rows = []
        for a,b,x,y in zip(whole[1]["attempts"],unit[1]["attempts"],whole[2],unit[2],strict=True):
            rows.append(dict(unit_target=b["plan"]["target"], same_request=x["message"]==y["message"],
                             same_response=x["response"]==y["response"], same_product=a["text"]==b["text"]))
        output[size] = rows
    order, data, _ = receipts(root, "midwhole", "k2")
    grade = decode(read(root/"results.json"))["arms"]["midwhole"]["k2"]["grades"]
    trials = []
    for item in data["attempts"][:2]:
        source = item["text"]
        require(digest(source.encode()) == grade["trial"+str(item["number"])]["product"], "source drift")
        row = {}
        for label, text in [("original",source), *compatibility(source)]:
            report = instruments.incident(order, text)
            trace = branching.trace(order,report)
            row[label] = dict(product=digest(text.encode()), passed=trace["passed"],
                              unobserved=sum(c["result"]=="unobserved" for c in trace["conditions"]),
                              public_issue=report["errors"][:1])
        trials.append(row)
    return dict(paired=output, historical_mid=trials)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(study()))
