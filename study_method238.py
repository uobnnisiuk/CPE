"""After results are known. How much was determined by the choice of the third job?"""
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
import sys

from cpe.plant import encode,require,version
from cpe.studio import construct
from study_preservation229 import receipts,replay,describe


def study(root=Path("records/e238")):
    rows = {}
    for key in (("q1",) if root.name=="e239" else ("q1","q2")):
        for b in "ab":
            mode = "baseunit"+b
            order,old,local = receipts(root,mode,key)
            other,alt,whole = receipts(root,"basealone"+b,key)
            require(order==other and len(local)==5 and len(whole)>=3,"wrong cohort")
            with ZipFile(root/(mode+".zip")) as z:
                raw = z.read(key+"/input.json")
            tasks = []
            original = construct.frontier
            def supply(*args):
                request = original(*args)
                tasks.append(request[0] if request else None)
                return request if len(tasks)==1 else None
            with patch.object(construct,"frontier",supply):
                book,detail = replay(raw,mode,local[:2]+whole[2:])
            drafts = book["attempts"]
            require(len(drafts)==len(detail["matched"])==len(tasks)+1,"shifted prefix")
            for i,d in enumerate(drafts):
                ref = (old if i<2 else alt)["attempts"][i]
                require(d["text"]==ref["text"] and d["screen"]==ref["screen"],"different measurement")
            require(book["current"]==alt["current"],"different product needs separate independent score")
            rows[key+"/"+mode] = dict(original=describe(old),mixed=describe(book),independent=describe(alt),
                    opportunities=tasks,trace=detail,second_unchanged=drafts[0]["text"]==drafts[1]["text"],
                    third_changed=drafts[2]["text"]!=old["attempts"][2]["text"],
                    products=[version(d["text"]) for d in drafts])
    return rows


if __name__=="__main__":
    sys.stdout.buffer.write(encode(study(*map(Path,sys.argv[1:]))))
