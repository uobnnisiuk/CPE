"""Known intervention only. Vary a displayed source or observation, not the worker."""
from pathlib import Path
import sys
from unittest.mock import patch

from cpe.plant import decode, encode, read, require, save_new
from cpe.studio import salvage
from cross_accumulate229 import public, score
from cross_continue227 import branch
from study_outcome import receipts


def ablate(original, omit):
    def reduced(order,drafts,live,installed):
        job = original(order,drafts,live,installed)
        if not job:
            return
        target,msg,ids = job
        text = msg["text"]
        code = "\nCurrent untrusted module:\n"+live["text"]
        note = "\nEvery tested draft missed these public cases. Current observations: "
        start = text.index(code)
        stop = start+len(code)
        require(text.startswith(note,stop),"source drift")
        end = text.index("\nReconsider the assumptions",stop)
        return target,dict(msg,text=text[:start]+(text[stop:end] if omit=="code" else code)+text[end:]),ids
    return reduced


def run(folder, saved=None, exams=None):
    rows, grades = {}, {}
    original = decode(read(Path("records/e229/branches.json")))
    for key,prior in original.items():
        if not key.endswith("-resume") or not prior["run"]["from_receipt"].count(None):
            continue
        era,mode,job,_ = key.split("-")
        root = Path("records")/era
        order,_,calls = receipts(root,mode,job)
        slot = prior["run"]["from_receipt"].index(None)
        head = [s for s in prior["run"]["steps"] if s["call"]<=slot]
        for omit in ("code","observations"):
            label = key+"-without-"+omit
            record = folder/label
            old = saved[label] if saved is not None else decode(read(record)) if record.exists() else None
            if saved is not None or record.exists():
                require(type(old) is dict and type(old["run"]["events"]) is list,"missing transcript")
            with patch.object(salvage,"unresolved",ablate(salvage.unresolved,omit)):
                row,book = branch(prior["run"]["mode"],order,calls,old["run"] if old else None)
            require(row["steps"][:len(head)]==head and row["from_receipt"][slot] is None
                    and row["from_receipt"].count(None)==1,"new starting point or budget")
            current = dict(run=row,public=public(book))
            rows[label] = current
            if old is None:
                save_new(record,encode(current))
                print(label,len(row["steps"]),flush=True)
            else:
                require(encode(current)==encode(old),"record drift")
            if exams:
                from studio_evidence import snapshot
                pins = decode(read(root/"results.json"))["criteria"]
                tests = decode(snapshot(exams/era/"exam",pins)[job+".exam.json"])
                grades[label] = score(order,book["attempts"],tests)
    require(rows and (saved is None or rows==saved),"coverage")
    return grades if exams else rows


if __name__=="__main__":
    action,path,*args = sys.argv[1:]
    path = Path(path)
    if action=="run":
        path.mkdir(exist_ok=True)
        save_new(path/"context.json",encode(run(path)))
    else:
        require(action in ("check","assess") and len(args)==int(action=="assess"),"mode")
        prior = decode(read(path))
        require(type(prior) is dict,"missing record")
        sys.stdout.buffer.write(encode(run(path.parent,prior,*map(Path,args))))
