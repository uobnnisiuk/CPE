"""Replay a position handoff against a new fixed input and a different receiver."""
import csv
from decimal import Decimal, ROUND_HALF_EVEN
from io import StringIO
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from cpe.generative.runtime import Inputs
from cpe.plant import Guard, Halt, Ledger, Plant, audit, decode, digest, encode, read, require, save_new, version
from cpe.resources import Bank, Device
import inspect_export197 as cad
from study_default197 import setting

REFERENCE = "017501187d6ac2bda786cbae8747d6da1ddded2946bbc88b97d28b2be09df77d"
MODES = ("default","mm","in")
FIXTURE = b"""(kicad_pcb (version 20221018) (generator test)
  (layers (0 "F.Cu" signal) (31 "B.Cu" signal) (37 "F.SilkS" user) (49 "F.Fab" user))
  (footprint "MARK" (layer "F.Cu") (at 38.1 6.35 90)
    (attr smd)
    (fp_text reference "X3" (at 0 0) (layer "F.SilkS"))
    (fp_text value "demo" (at 0 0) (layer "F.Fab"))
  )
  (footprint "MARK" (layer "F.Cu") (at 5 11.3 0)
    (attr smd)
    (fp_text reference "X2" (at 0 0) (layer "F.SilkS"))
    (fp_text value "demo" (at 0 0) (layer "F.Fab"))
  )
)
"""
GOAL = dict(unit="um",origin="absolute",vertical="down",rotation="as exported",
            positions={"X2":[5000,11300,0],"X3":[38100,6350,90]})


def prior():
    raw = read(Path(__file__).parent/"records/e197/equipment.json")
    require(digest(raw)==REFERENCE,"review prior installation")
    cad.check(raw)
    return decode(raw)["facts"]["options"]


def observe(key):
    if key in ("version","options"):
        return cad.observe(key)
    require(key in MODES,"unsupported export")
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        save_new(root/"a.kicad_pcb",FIXTURE)
        try:
            if digest(read(Path(cad.CLI)))!=cad.BINARY:
                return None
            subprocess.run([cad.CLI,*cad.COMMANDS[key]],preexec_fn=cad.confine,cwd=root,
                           timeout=5,check=True,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL,env=dict(HOME=str(root),TMPDIR=str(root),
                                                             PATH="/usr/bin:/bin",LC_ALL="C.UTF-8"))
            require(read(root/"a.kicad_pcb")==FIXTURE,"fixture changed")
            result = read(root/"observed.csv")
            return result.decode("ascii") if len(result)<=1024 else None
        except (Halt,OSError,UnicodeError,subprocess.SubprocessError):
            return None


def coordinates(raw,unit):
    """Only the two known top-side test markers, independent of row order."""
    factor = {"mm":1000,"in":25400}.get(unit)
    if not factor or not isinstance(raw,str) or len(raw)>1024:
        return None
    try:
        heading,*rows = csv.reader(StringIO(raw),strict=True)
        if heading!=cad.GOAL["columns"] or len(rows)!=2:
            return None
        positions = {}
        for ref,value,package,x,y,rot,side in rows:
            if ref in positions or ref not in GOAL["positions"] or (value,package,side)!=("demo","MARK","top"):
                return None
            if not all(re.fullmatch(r"-?[0-9]{1,5}(?:[.][0-9]{1,6})?",v) for v in (x,y,rot)):
                return None
            if Decimal(rot)!=GOAL["positions"][ref][2]:
                return None
            positions[ref] = [int((v*factor).to_integral_value(rounding=ROUND_HALF_EVEN))
                              for v in (Decimal(x),-Decimal(y))]+[int(Decimal(rot))]
        return positions
    except (ValueError,csv.Error):
        return None


def handoff(origin,pin,key,raw,approved):
    """Use the producer's sealed metadata, not a unit estimated from the CSV."""
    if type(origin) is not dict or key not in MODES or version(origin)!=pin:
        return "hold"
    if not isinstance(raw,str) or not raw.isascii() or len(raw)>1024 or origin.get("output")!=digest(raw.encode()):
        return "hold"
    if (origin.get("version")!=cad.VERSION or origin.get("binary")!=cad.BINARY
            or origin.get("fixture")!=digest(FIXTURE) or origin.get("args")!=cad.COMMANDS[key]):
        return "hold"
    options = origin.get("options")
    if key=="default" and (not options or options!=approved):
        return "hold"
    unit = setting(origin["args"],options or {})
    positions = coordinates(raw,unit)
    if positions!=GOAL["positions"]:
        return "hold"
    return dict(source_unit=unit,positions=positions)


def study(reader):
    approved = prior()
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        ledger = Ledger(Plant(root),"transfer")
        save_new(root/"goal.json",encode(GOAL))
        guard = Guard(ledger,Inputs(root/"goal.json",Path(__file__)))
        bank = Bank([Device("kicad-pos/2",cad.SPEC,frozenset({"L1"}),reader,capacity=5)])
        ledger.put("L4","objective",dict(scope="two markers, integer micrometres"))
        ledger.put("L3","g1",GOAL)
        ledger.put("L3","g2",dict(prior=REFERENCE,commands=cad.COMMANDS,inventory=bank.inventory(),
                                  binary=cad.BINARY,fixture=digest(FIXTURE)))
        facts,pins,origins = {},{},{}
        for key in ("version","options",*MODES):
            if key!="version" and facts["version"]!=cad.VERSION:
                break
            with guard.commit("L3","measure "+key):
                ledger.send("control","L3","L2","Execute",case=key)
            facts[key] = bank.allocate(guard,cad.SPEC,"L1").run(key)
            guard.check()
            if key in MODES and isinstance(facts[key],str):
                origins[key] = dict(version=facts["version"],binary=cad.BINARY,
                                    fixture=digest(FIXTURE),args=cad.COMMANDS[key],
                                    options=facts["options"],output=digest(facts[key].encode()))
                pins[key] = version(origins[key])
                ledger.send("data","L1","L2","Exported",case=key,pin=pins[key])
        ledger.put("L1","g3",dict(facts=facts,origins=origins))
        ledger.verify()
        readback = {k:handoff(origins.get(k),pins.get(k),k,facts.get(k),approved) for k in MODES}
        direct = {k:coordinates(facts.get(k),"mm")==GOAL["positions"] for k in MODES}
        controls = {}
        if len(origins)==len(MODES):
            src,raw = origins["default"],facts["default"]
            controls["swapped"] = handoff(src,pins["default"],"default",facts["mm"],approved)
            controls["same_bytes_other_command"] = handoff(src,pins["default"],"in",facts["in"],approved)
            for key,change in (("no_help",dict(options=None)),
                               ("other_help",dict(options=dict(approved,units='--units [default: "mm"]'))),
                               ("other_version",dict(version="unknown"))):
                altered = dict(src,**change)
                controls[key] = handoff(altered,version(altered),"default",raw,approved)
        summary = dict(readback=readback,assume_mm=direct,controls=controls)
        ledger.put("L3","summary",summary)
        ledger.put("L4","decision",dict(qualified=False,scope="fixture only"))
        ledger.verify()
        ledger.seal()
        return dict(facts=facts,origins=origins,pins=pins,summary=summary,
                    calls=guard.calls,evidence=audit(ledger.path),qualified=False)


def check(raw):
    report = study(decode(raw)["facts"].get)
    require(encode(report)==raw,"transfer record drift")
    result = report["summary"]
    require(report["calls"]==5 and report["facts"]["default"]==report["facts"]["in"]
            and result["assume_mm"]=={"mm":True,"default":False,"in":False}
            and all(result["readback"][k]==dict(source_unit="mm" if k=="mm" else "in",
                                                positions=GOAL["positions"]) for k in MODES)
            and len(result["controls"])==5 and all(v=="hold" for v in result["controls"].values()),
            "transfer controls not established")


if __name__=="__main__":
    if sys.argv[1:]==["observe"]:
        sys.stdout.buffer.write(encode(study(observe)))
    else:
        require(len(sys.argv)==3 and sys.argv[1]=="check","select observe or check")
        check(read(Path(sys.argv[2])))
