"""Replay at the manufacturing version. The transcript and all marks are read-only."""
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory


def verify(era):
    tag = "cpe-"+era+"-v1"
    print(tag,flush=True)
    with TemporaryDirectory() as tmp:
        data=run(["git","archive","refs/tags/"+tag],check=True,capture_output=True).stdout
        run(["tar","-xf","-"],input=data,cwd=tmp,check=True)
        root=Path(tmp)/"records"/era
        def output(*args):
            return run(["python3","-B",*args],cwd=tmp,check=True,stdout=-1).stdout
        print(output("studio_evidence.py","check","examples/"+era,root).decode().strip())
        checks=[("comparison","study_freedom",root),("curve","study_redesign",root),
                ("workshop","study_workshop",era),("challenges","challenge_revision",era),
                ("production","study_reinvestment",era)]
        if (root/"calls.json").exists():
            checks.append(("calls","study_calls",root))
        for name,script,arg in checks:
            if output(script+".py",arg)!=(root/(name+".json")).read_bytes():
                raise SystemExit(era+" changed "+name)
        if era=="e119" and output("study_series114.py")!=(root/"series.json").read_bytes():
            raise SystemExit("series drift")
        if era=="e117":
            print(output("cross_e117.py","check").decode().strip())
        for v in ("312","314"):
            if not (root/("python"+v+".txt")).read_text().rstrip().endswith("\nOK"):
                raise SystemExit("missing full regression")


if __name__=="__main__":
    for era in sys.argv[1:]:
        if not era.isalnum() or not era.startswith("e"):
            raise SystemExit("bad era")
        verify(era)
