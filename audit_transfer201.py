"""Check marker coordinates from fixture text and captured CSV without the production reader."""
from fractions import Fraction
import csv
from io import StringIO
from pathlib import Path
import re
import sys

from cpe.plant import decode, encode, read, require
from inspect_transfer201 import FIXTURE


def review(measurement):
    captures = re.findall(r'\(footprint "MARK" \(layer "F.Cu"\) \(at ([0-9.]+) ([0-9.]+) ([0-9.]+)\)'
                          r'\s+\(attr smd\)\s+\(fp_text reference "(X[0-9])"', FIXTURE.decode())
    expected = {ref:[Fraction(x)*1000,Fraction(y)*1000,Fraction(angle)] for x,y,angle,ref in captures}
    require(len(captures)==len(expected)==2,"fixture changed")
    rows = {}
    for name,scale in (("mm",1000),("in",25400),("default",25400)):
        matches = rows[name] = {}
        for row in csv.DictReader(StringIO(measurement["facts"][name])):
            ref = row["Ref"]
            require(ref in expected and ref not in matches and row["Side"]=="top","marker mismatch")
            values = [Fraction(row["PosX"])*scale,-Fraction(row["PosY"])*scale,Fraction(row["Rot"])]
            residual = [v-target for v,target in zip(values,expected[ref],strict=True)]
            require(residual[-1]==0 and all(abs(z)<Fraction(1,2) for z in residual),"outside resolution")
            reported = measurement["summary"]["readback"][name]["positions"][ref]
            require(reported==expected[ref],"wrong consumer position")
            matches[ref] = [str(v) for v in residual[:2]]
        require(matches.keys()==expected.keys(),"marker missing")
    return dict(residual_um=rows,scope="two known top markers, no tie or extra transform")


if __name__=="__main__":
    sys.stdout.buffer.write(encode(review(decode(read(Path(sys.argv[1]))))))
