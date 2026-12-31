"""Post-seal ablation. Keep the choice of function and remove only the appended note."""
from pathlib import Path
import sys
from unittest.mock import patch

from cpe.plant import decode, encode, read, require, save_new, version
from cpe.studio import resolution
from cross_continue227 import branch
from cross_accumulate229 import public, score
from study_outcome import receipts


def run(folder, saved=None, exams=None):
    require(exams is None or type(saved) is dict,"sealed trials required")
    rows,grades = {},{}
    for label,r in decode(read(Path("records/e232/continued.json"))).items():
        era,mode,q = label.split("-")
        root = Path("records")/era
        order,_,calls = receipts(root,mode,q)
        op, = r["observations"]["follow_up"]
        i = op["call"]-1
        if calls[i]["message"].get("start")=="def "+op["target"]+"(xs):\n":
            continue
        require(not calls[i]["message"].get("start"),"unexpected scope")
        path = folder/label
        prior = None
        if saved is not None or path.exists():
            prior = saved[label] if saved is not None else decode(read(path))
            require(type(prior) is dict and type(prior.get("run")) is dict and
                    type(prior["run"].get("events")) is list,"missing transcript")
        notes = []
        redirect = resolution.redirect

        def strip(*args):
            result = redirect(*args)
            if result:
                name,note = result
                notes.append(note)
                return name,""

        style = "baserefocus"+mode[-1]
        with patch.object(resolution,"redirect",strip):
            record,book = branch(style,order,calls,prior["run"] if prior else None)
        note, = notes
        def issued(row):
            return [e["details"] for e in row["events"] if e["event"]=="Inference"]
        old,new = issued(r["run"]),issued(record)
        original = old[i]["message"]
        require(original["text"].count(note)==1 and len(note.encode())==op["bytes"] and
                dict(original,text=original["text"].replace(note,""))==new[i]["message"]
                and old[i]["seed"]==new[i]["seed"] and
                old[i]["maximum"]==new[i]["maximum"] and
                record["from_receipt"][:i]==r["run"]["from_receipt"][:i] and
                record["steps"][:i]==r["run"]["steps"][:i],"unmatched comparison")
        result = rows[label] = dict(run=record,public=public(book),note=version(note),
                                   same_text=old[i]["response"]["text"]==new[i]["response"]["text"],
                                   same_final=record["steps"][record["steps"][-1]["active"]-1]["body"]==
                                   r["run"]["steps"][r["run"]["steps"][-1]["active"]-1]["body"])
        if prior is None:
            save_new(path,encode(result))
            print(label,record["from_receipt"].count(None),flush=True)
        else:
            require(encode(prior)==encode(result),"changed ablation")
        if exams:
            from studio_evidence import snapshot
            pins = decode(read(root/"results.json"))["criteria"]
            tests = decode(snapshot(exams/era/"exam",pins)[q+".exam.json"])
            grades[label] = score(order,book["attempts"],tests)
    require(len(rows)==4 and (saved is None or saved==rows),"coverage")
    return grades if exams else rows


if __name__=="__main__":
    task,where,*args = sys.argv[1:]
    path = Path(where)
    if task=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"target.json",encode(run(path)))
    else:
        require(task in ("check","assess") and len(args)==int(task=="assess"),"input")
        saved = decode(read(path))
        require(type(saved) is dict,"missing trials")
        sys.stdout.buffer.write(encode(run(path.parent,saved,*map(Path,args))))
