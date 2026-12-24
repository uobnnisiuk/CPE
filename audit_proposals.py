"""After all live trials, ask whether an unused SQL proposal could even run.
Never supply this output to generation or to acceptance.
"""
from pathlib import Path
import sys
from zipfile import ZipFile

from cpe.plant import decode, encode, version
from cpe.studio import session, tables
from study_freedom import summarize


def postmortem(root):
    score = summarize(root)
    out = {}
    for mode in ("query",):
        with ZipFile(root/(mode+".zip")) as z:
            for key in score["orders"]:
                request = decode(z.read(key+"/input.json"))
                events = [decode(line) for line in z.read(key+"/runs/job/events.jsonl").splitlines()]
                checks = []
                candidate = None
                for item in events:
                    d = item["details"]
                    if item["event"] == "Inference" and d["node"] == "intent" and d["state"]=="ok":
                        plan = session.parse(d["response"]["text"], d["message"])
                        candidate = None
                        if plan and plan["op"] == "sql":
                            text = plan["input"].strip()
                            if text.lower().startswith(("select ", "with ")) and "\x00" not in text:
                                candidate = (d["number"], text)
                    if item["event"] == "Tool" and d["device"] == tables.DEVICES["sql"].identity and candidate:
                        number, code = candidate
                        result = tables.run(request, "sql", code)
                        checks.append(dict(intent_call=number, input=version(code),
                                           hypothetical_status=result["status"], observation=version(result),
                                           extra_executions=result.get("executions"),
                                           live_status=d["result"]["status"],
                                           same_result=result==d["result"]))
                        candidate = None
                out[key] = checks
    return out


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(postmortem(Path("records/e61"))))
