"""Opt-in research preflight. Never open a project or register a CAD service.

Only 'observe' invokes the trusted local installation. 'check' works solely
on a frozen observation, even if this computer has no CAD tools.
"""
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from cpe.generative.runtime import Inputs
from cpe.plant import Guard, Ledger, Plant, audit, decode, encode, read, require, save_new, version
from cpe.resources import Bank, Device, Need

COMMANDS = ("version","sch","pcb","sch export","pcb export")
REQUIRED = {"automated_checks":["sch erc","pcb drc"],
            "assembly_exchange":["sch export netlist","pcb export pos","pcb export step"]}
SPEC = Need("inventory","cad","cli-advertisement/1","informational","research")


def extract(key, output):
    if key=="version":
        return output.strip() if re.fullmatch(r"\d+\.\d+\.\d+",output.strip()) else None
    heading = output.splitlines()[0] if output else ""
    usage = re.fullmatch(r"Usage: "+key.split()[-1]+r" \[-h\] \{([a-z0-9,-]+)\}",heading)
    if usage is None:
        return None
    names = usage[1].split(",")
    if not all(names) or len(names)!=len(set(names)):
        return None
    return sorted(names)


def observe():
    def ask(key):
        args = ["version"] if key=="version" else key.split()+["--help"]
        with TemporaryDirectory() as home:
            try:
                result = subprocess.run(["/usr/bin/kicad-cli",*args],cwd=home,
                    env=dict(HOME=home,PATH="/usr/bin:/bin",LC_ALL="C.UTF-8"),
                    stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                    check=True,timeout=4)
                return extract(key,result.stdout.decode())
            except (OSError,UnicodeError,subprocess.SubprocessError):
                return None
    return {key:ask(key) for key in COMMANDS}


def assess(facts):
    require(facts.keys()==set(COMMANDS),"missing observation")
    def advertised(path):
        items = path.split()
        for i in range(1,len(items)):
            options = facts[" ".join(items[:i])]
            if options is None:
                return "unknown"
            if items[i] not in options:
                return "absent"
        return "listed"
    return {k:{p:advertised(p) for p in paths} for k,paths in REQUIRED.items()}


def study(reader):
    with TemporaryDirectory() as home:
        root = Path(home)
        ledger = Ledger(Plant(root),"readiness")
        save_new(root/"input.json",encode(REQUIRED))
        guard = Guard(ledger,Inputs(root/"input.json",Path(__file__)))
        device = Device("kicad-help/1", SPEC, frozenset({"L1"}),reader,capacity=1)
        bank = Bank([device])
        ledger.put("L4","objective",dict(scope="identify advertised operations only"))
        ledger.put("L3","g1",REQUIRED)
        ledger.put("L3","g2",dict(commands=COMMANDS,inventory=bank.inventory()))
        with guard.commit("L3","read installation capabilities"):
            ledger.send("control","L3","L2","Execute",device=device.identity)
        chosen = bank.allocate(guard,SPEC,"L1")
        facts = chosen.run()
        guard.check()
        ledger.put("L1","g3",facts)
        ledger.put("L3","summary",assess(facts))
        ledger.put("L4","decision",dict(qualified=False,needs="independent functional validation"))
        ledger.verify()
        ledger.seal()
        return dict(facts=facts,observations=assess(facts),identity=device.identity,
                    inputs=version(REQUIRED),evidence=audit(ledger.path),qualified=False)


if __name__=="__main__":
    if sys.argv[1:]==["observe"]:
        sys.stdout.buffer.write(encode(study(observe)))
    else:
        require(len(sys.argv)==3 and sys.argv[1]=="check","select observe or check")
        evidence = read(Path(sys.argv[2]))
        require(encode(study(lambda:decode(evidence)["facts"]))==evidence,"preflight drift")
