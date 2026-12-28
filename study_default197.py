"""Post-measurement engineering check on the frozen producer and local options only."""
from decimal import Decimal
from pathlib import Path
import re
import sys

from cpe.plant import decode, encode, read, require
from inspect_export197 import BINARY, COMMANDS, VERSION, assess, check


def setting(args,options):
    # Neither estimates from the coordinates nor executes a command. Restrict
    # interpretation to the three constant CSV operations already exercised.
    if not any(args==COMMANDS[k] for k in ("default","mm","in")):
        return None
    if "--units" in args:
        return args[args.index("--units")+1]
    raw = options.get("units")
    if isinstance(raw,str):
        match = re.fullmatch(r'--units \[default: "(mm|in)"\]',raw)
        if match:
            return match[1]
    return None


def report(raw):
    blob = decode(raw)
    facts = blob["facts"]
    require(blob["binary"]==BINARY and facts["version"]==VERSION,"new producer")
    bound = {k:setting(COMMANDS[k],facts["options"]) for k in ("default","mm","in")}
    report = {}
    for k,value in bound.items():
        factor = {"in":Decimal("25.4"),"mm":Decimal("1")}.get(value)
        report[k] = dict(setting=value,readback=assess(facts[k],factor) if factor else "hold")
    # Negative controls on evidence, separate from the three observed runs.
    default = COMMANDS["default"]
    require(setting(default,{}) is None and setting(default,{"units":"unverified"}) is None
            and setting(default+["--units","mm","--units","in"],facts["options"]) is None,
            "missing provenance passed")
    altered = setting(default,dict(units='--units [default: "mm"]'))
    report["altered_help"] = dict(setting=altered,readback=assess(facts["default"]))
    check(raw)
    require(all(report[k]["readback"]=="matches mm" for k in bound)
            and altered=="mm" and report["altered_help"]["readback"]=="coordinate mismatch",
            "failed control")
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(encode(report(read(Path(sys.argv[1])))))
