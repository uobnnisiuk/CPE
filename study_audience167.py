"""Post-seal comparison of first drafts, retained versions and dispatches.

Exact excerpts ignore outer whitespace. Runs count adjacent whitespace-separated
words including punctuation and case. Overlap is descriptive, not a quality test.
"""
from difflib import SequenceMatcher
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require, version
from cpe.studio.factsheet import audience
from cpe.studio.lineage import Lineage
from cpe.studio.work import content
from cpe.studio.workshop import brief
from studio_evidence import candidates
from study_freedom import summarize
from study_outcome import receipts, trace
from study_workshop import ordered


def longest(source, text):
    return SequenceMatcher(None, source.split(), text.split(), autojunk=False).find_longest_match().size


def overlap(files, text):
    body = text.strip()
    sources = {}
    for name, doc in files.items():
        source = doc.strip()
        sources[name] = dict(words=len(source.split()), longest_words=longest(source,body),
            same=body==source, draft_in_source=body in source,
            source_in_draft=bool(source) and source in body,
            lines=[i for i,line in enumerate(doc.splitlines(),1) if line.strip() and line.strip() in body])
    return dict(words=len(body.split()), sources=sources)


def history(order, data, grades):
    graph = Lineage(**data["trial_graph"])
    drafts = data["attempts"]
    active, rows = None, []
    for node in ordered(graph):
        kind, value = node["kind"], node["value"]
        if kind=="use":
            require(value["number"]==active,"assessment on inactive draft")
        if kind=="retention":
            draft = drafts[len(rows)]
            candidate = graph.get(draft["candidate"])
            text = draft["text"]
            require(draft["base"]==active and draft["decision"]==version(node)
                    and draft["candidate"] in node["parents"] and candidate["kind"]=="candidate"
                    and candidate["value"]==dict(text=version(text),number=draft["number"],plan=draft["plan"])
                    and draft["selected"]==value["selected"],"retention drift")
            old = drafts[active-1]["text"] if active else None
            active = value["selected"]
            kept = drafts[active-1]["text"]
            grade = grades["trial"+str(draft["number"])]
            rows.append(dict(number=draft["number"],base=draft["base"],route=draft["plan"]["route"],
                product=grade["product"],passed=grade["passed"],votes=grade["votes"],
                selected=active,selected_passed=grades["trial"+str(active)]["passed"],
                selected_changed=kept!=old if old else None,
                longest_from_first=longest(data["first"],text),**overlap(order["files"],text)))
        if kind=="stop":
            require(value==dict(attempts=len(rows),selected=active,reason=data["stop"])
                    and len(rows)==len(drafts),"stop drift")
    return rows


def study(root):
    arms = decode(read(root/"results.json"))["arms"]
    from cpe.studio.use import initial_request, initial_text
    modes = ["audiencefirst","deliveronly"] if root.name in ("e171","e173") else ["outcome","audiencefirst"]
    if root.name=="e175":
        modes = ["audiencefirst","readback"]
    require(decode(read(root/"campaign.json"))["modes"]==modes,"wrong comparison")
    costs = summarize(root)["orders"]
    result = {}
    for key in costs:
        pair, decisions, inputs = {}, {}, []
        for mode in modes:
            order,data,calls = receipts(root,mode,key)
            row = arms[mode][key]
            grades = row["grades"]
            first = calls[0]
            prompt = (initial_request(order) if mode=="deliveronly" else brief(order) if mode=="outcome" else
                      audience(order)+" Keep source wording when it already meets the request.")
            require(first["node"]=="draft" and first["state"]=="ok" and
                    first["message"]==dict(format="text",text=prompt.replace("<|","< |")),
                    "initial instruction")
            inputs.append((order,first["seed"],first["device"],first["maximum"]))
            raw = first["response"]["text"]
            initial = (initial_text if mode=="deliveronly" else content)(raw,order)
            # Blocked production can retain a measured first draft but cannot ship it.
            items = candidates(data or dict(first=initial),mode)
            require(items["first"]==initial and items.keys()==grades.keys(),"unbound draft")
            for slot, text in items.items():
                grade = grades[slot]
                require(grade["product"]==digest(text.encode()) and
                        decisions.setdefault(grade["product"],grade)==grade and
                        grade["passed"] is (grade["technical"]["verdict"]=="Review"
                                            and grade["votes"]==[True,True]),"grade drift")
            checks, edits = trace(order,data,calls,grades)
            drafts = history(order,data,grades) if data else []
            if row["file"]:
                path = root/"products"/mode/key/"runs/dispatch/argument.txt"
                require(row["file"]==path.name and read(path)==items["current"].encode(),"dispatch drift")
            pair[mode] = dict(first=grades["first"]["passed"],current=costs[key][mode]["current"],
                selected=drafts[-1]["selected"] if drafts else None,
                retained_first=items["current"]==initial if data else None,
                delivered=bool(row["file"]),stop=data["stop"] if data else row["usage"]["reason"],
                assessments=checks,edits=edits,drafts=drafts)
            if mode=="deliveronly":
                marker = raw.strip()
                pair[mode]["copied"] = (marker[1:] if marker.startswith("@") and
                                        marker[1:] in order["files"] else None)
            if not data:
                pair[mode]["recovered_first"] = overlap(order["files"],initial)
        require(inputs[0]==inputs[1],"different order, seed, device or output cap")
        a,b = (arms[m][key]["grades"]["first"]["product"] for m in modes)
        result[key] = dict(same_first_product=a==b,arms=pair)
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(Path("records")/(sys.argv[1] if len(sys.argv)>1 else "e167"))))
