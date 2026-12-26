"""Rebuild post-production statistics at each release. Never repeat an inference."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import sys


def check(era, private=None):
    if era not in ("e121","e122","e123","e124","e125","e126","e127"):
        raise ValueError(era)
    tag = "cpe-"+era+"-v1"
    print(tag,flush=True)
    with TemporaryDirectory() as tmp:
        blob = run(["git","archive","refs/tags/"+tag],stdout=-1,check=True).stdout
        run(["tar","-xf","-"],cwd=tmp,check=True,input=blob)

        def execute(*args):
            return run(["python3","-B",*args],cwd=tmp,check=True,stdout=-1).stdout

        destination = Path(tmp)/"records"/era
        controls = [private/era] if private else []
        exams = [private/era/"exam"] if private else []
        print(execute("studio_evidence.py","check","examples/"+era,destination,*exams).decode().strip())
        print(execute("cross_modeling.py","check",era,*controls).decode().strip())
        scripts = {"comparison":["study_freedom.py",destination],
                   "curve":["study_redesign.py",destination],
                   "workshop":["study_workshop.py",era],
                   "modeling":["study_modeling.py",era],
                   "challenges":["challenge_revision.py",era]}
        if private:
            scripts["axes"] = ["study_axes.py",destination,*controls]
        if era=="e122":
            scripts["series"] = ["study_modeling.py","e121","e122"]
        for name, argv in scripts.items():
            if execute(*argv)!=(destination/(name+".json")).read_bytes():
                raise ValueError("changed "+name)
        for v in ("312","314"):
            if not (destination/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                raise ValueError("missing regression")


if __name__=="__main__":
    check(sys.argv[1],Path(sys.argv[2]).resolve() if len(sys.argv)==3 else None)
