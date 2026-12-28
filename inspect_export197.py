"""Fixed, product-independent position export. Only observe invokes local CAD."""
import csv
import ctypes as ct
from decimal import Decimal
from io import StringIO
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory

from cpe.generative.runtime import Inputs
from cpe.plant import Guard, Ledger, Plant, audit, decode, digest, encode, read, require, save_new
from cpe.resources import Bank, Device, Need
from inspect_cli194 import extract

CLI = "/usr/bin/kicad-cli"
VERSION = "7.0.11"
BINARY = "390de70be2e43114fec97941fe3f72dcd70a254c03303a116369ba58a93d14a0"
SPEC = Need("position-export","cad","marker-csv/1","fixed-sample","research")
FIXTURE = b"""(kicad_pcb (version 20221018) (generator test)
  (layers (0 "F.Cu" signal) (31 "B.Cu" signal) (37 "F.SilkS" user) (49 "F.Fab" user))
  (footprint "MARK" (layer "F.Cu") (at 25.4 12.7 90)
    (attr smd)
    (fp_text reference "X1" (at 0 0) (layer "F.SilkS"))
    (fp_text value "demo" (at 0 0) (layer "F.Fab"))
  )
)
"""
# Reader contract, including the chosen direction of its vertical axis.
GOAL = dict(columns="Ref,Val,Package,PosX,PosY,Rot,Side".split(","),
            row=["X1","demo","MARK","25.4","-12.7","90","top"],units="mm")
COMMANDS = {"version":["version"]}
for unit in ("mm","in"):
    COMMANDS[unit] = ["pcb","export","pos","--output","observed.csv","--side","front",
                      "--units",unit,"--format","csv","a.kicad_pcb"]


COMMANDS["default"] = [a for a in COMMANDS["mm"] if a not in ("--units","mm")]
COMMANDS["options"] = ["pcb","export","pos","--help","a.kicad_pcb"]


def options(text):
    """Extract option names and raw CLI defaults, never instructions or paths."""
    found = {}
    for line in text.splitlines():
        m = re.fullmatch(r'  --([a-z]+)\s+.*?\[default: "([a-z]+)"\]\s*',line)
        if m:
            if m[1] in found or m[1] not in {"side","units","format"}:
                return None
            found[m[1]] = "--"+m[1]+" "+line[line.rindex("[") :].strip()
    return found if len(found)==3 else None


def confine():
    """Trusted CLI and constant data only. Restrict this single-threaded command's child."""
    if sys.platform != "linux" or os.uname().machine != "x86_64":
        raise OSError("Linux x86-64 required")
    for what, cap in ((resource.RLIMIT_CPU,3),(resource.RLIMIT_AS,2 << 30),
                      (resource.RLIMIT_FSIZE,1 << 20),(resource.RLIMIT_CORE,0)):
        resource.setrlimit(what,(cap,cap))
    libc = ct.CDLL(None)
    sec = ct.CDLL("libseccomp.so.2")
    sec.seccomp_init.restype = ct.c_void_p
    sec.seccomp_rule_add.argtypes = [ct.c_void_p,ct.c_uint32,ct.c_int,ct.c_uint]
    sec.seccomp_load.argtypes = [ct.c_void_p]
    # PR_SET_NO_NEW_PRIVS, Landlock create_ruleset/add_rule/restrict_self on x86-64.
    if libc.prctl(38,1,0,0,0) or libc.syscall(444,0,0,1)<3:
        raise OSError("Landlock ABI 3 required")
    fs = (1<<15)-1  # ABI 3 through TRUNCATE
    fd = libc.syscall(444,ct.byref(ct.c_uint64(fs)),8,0)
    if fd<0:
        raise OSError("ruleset")
    # Read files/dirs in runtime trees, execute only the CLI and dynamic loader.
    # In cwd additionally allow write, remove, mkdir, create file and truncate.
    work = 12 | 2 | 16 | 32 | 128 | 256 | 16384
    for path,mask in [(".",work),("/usr/lib",12),("/usr/share",12),(CLI,5),
                      ("/lib64/ld-linux-x86-64.so.2",5),("/etc/ld.so.cache",4),("/etc/fonts",12)]:
        parent = os.open(path,os.O_PATH)
        rule = (ct.c_uint64*2)(mask,parent)
        if libc.syscall(445,fd,1,ct.byref(rule),0):
            raise OSError("landlock path")
        os.close(parent)
    if libc.syscall(446,fd,0):
        raise OSError("restrict")
    os.close(fd)
    ctx = sec.seccomp_init(0x7fff0000)
    if not ctx:
        raise OSError("filter")
    for name in [b"socket",b"connect",b"io_uring_setup"]:
        nr = sec.seccomp_syscall_resolve_name(name)
        if nr<0 or sec.seccomp_rule_add(ctx,0x00050001,nr,0):
            raise OSError("seccomp rule")
    if sec.seccomp_load(ctx):
        raise OSError("seccomp load")


def observe(key):
    args = COMMANDS[key]
    if not Path(CLI).is_file() or Path(CLI).is_symlink() or Path(CLI).stat().st_size>2_000_000:
        return None
    if digest(read(Path(CLI)))!=BINARY:
        return None
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        if key!="version":
            save_new(root/"a.kicad_pcb",FIXTURE)
        try:
            p = subprocess.run([CLI,*args],preexec_fn=confine,cwd=root,timeout=5,
                               env=dict(HOME=str(root),PATH="/usr/bin:/bin",
                                        LC_ALL="C.UTF-8",TMPDIR=str(root)),
                               stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL)
            if p.returncode:
                return None
            if key=="version":
                return extract(key,p.stdout.decode("ascii"))
            if key=="options":
                return options(p.stdout.decode("ascii"))
            out = root/"observed.csv"
            if not out.is_file() or out.is_symlink() or out.stat().st_size>1024:
                return None
            require(read(root/"a.kicad_pcb")==FIXTURE,"fixture modified")
            return read(out).decode("ascii")
        except (OSError,UnicodeError,subprocess.SubprocessError):
            return None


def assess(raw,scale=1):
    if raw is None:
        return "unknown"
    if not isinstance(raw,str) or len(raw)>1024:
        return "malformed"
    try:
        heading,row = list(csv.reader(StringIO(raw),strict=True))
    except (ValueError,csv.Error):
        return "malformed"
    if heading!=GOAL["columns"] or len(row)!=len(heading):
        return "malformed"
    want = GOAL["row"]
    if not all(re.fullmatch(r"-?[0-9]{1,5}(?:[.][0-9]{1,6})?",v) for v in row[3:6]):
        return "malformed"
    if row[:3]!=want[:3] or row[6]!=want[6] or Decimal(row[5])!=Decimal(want[5]):
        return "metadata mismatch"
    if any(Decimal(row[i])*scale!=Decimal(want[i]) for i in (3,4)):
        return "coordinate mismatch"
    return "matches mm"


def study(reader):
    with TemporaryDirectory() as home:
        root = Path(home)
        ledger = Ledger(Plant(root),"position")
        save_new(root/"goal.json",encode(GOAL))
        guard = Guard(ledger,Inputs(root/"goal.json",Path(__file__)))
        device = Device("kicad-pos/1",SPEC,frozenset({"L1"}),reader,capacity=len(COMMANDS))
        bank = Bank([device])
        ledger.put("L4","objective",dict(scope="one synthetic marker with explicit and default units"))
        ledger.put("L3","g1",GOAL)
        ledger.put("L3","g2",dict(commands=COMMANDS,binary=BINARY,inventory=bank.inventory(),
                                  version=VERSION,fixture=digest(FIXTURE)))
        facts = {}
        for key in COMMANDS:
            if key!="version" and facts["version"]!=VERSION:
                break
            with guard.commit("L3","measure "+key):
                ledger.send("control","L3","L2","Execute",device=device.identity,case=key)
            facts[key] = bank.allocate(guard,SPEC,"L1").run(key)
            guard.check()
        ledger.put("L1","g3",facts)
        observed = {k:assess(facts.get(k)) for k in ("mm","in","default")}
        observed["in_after_conversion"] = assess(facts.get("in"),Decimal("25.4"))
        ledger.put("L3","summary",observed)
        ledger.put("L4","decision",dict(qualified=False,scope="fixture only"))
        ledger.verify()
        ledger.seal()
        return dict(facts=facts,observations=observed,calls=guard.calls,
                    identity=device.identity,fixture=digest(FIXTURE),binary=BINARY,
                    evidence=audit(ledger.path),qualified=False)


def check(raw):
    facts = decode(raw)["facts"]
    require(encode(study(facts.get))==raw,"export observation drift")
    require(facts.get("options")=={k:'--'+k+' [default: "'+v+'"]'
            for k,v in (("side","both"),("format","ascii"),("units","in"))}
            and facts.get("default")==facts.get("in") and facts.get("version")==VERSION and assess(facts["mm"])=="matches mm"
            and assess(facts["in"])=="coordinate mismatch"
            and assess(facts["in"],Decimal("25.4"))=="matches mm","controls not established")


if __name__=="__main__":
    if sys.argv[1:]==["observe"]:
        sys.stdout.buffer.write(encode(study(observe)))
    else:
        require(len(sys.argv)==3 and sys.argv[1]=="check","select observe or check")
        check(read(Path(sys.argv[2])))
