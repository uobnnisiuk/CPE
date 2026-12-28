"""Probe requirements by source. Keep the original operation and check the conjunction."""
from ..plant import version
from . import finite, ground, instruments as io, lab_worker, reinvest

LIMIT = 900


def names(order):
    return ["s"+str(i) for i in range(len(order["files"]))]


def request(order,prompt):
    labels = dict(zip(names(order),sorted(order["files"]),strict=True))
    task = ("Complete the indented body of audit(xs). Input: one finished proposal in order "
            +io.compact(order["fields"])+". Return a flat Python dict of bools with exactly "
            "these keys, one per source: "+io.compact(labels)+". For EACH file, turn each "
            "sentence into an actual test of the proposal. An allocation or specified outcome "
            "can imply an exact equality even without an equation. Verify the whole result. "
            "Interpret exceptions using all sources; only enforce applicable rules. "
            "Combine all tests for a file with and. Use local variables. No search or prose.")
    text = prompt(order,"audit",[],{},task).replace("with xs=[]","with xs in field order",1)
    return dict(format="python",start="def audit(xs):\n"+finite.unpack(order["fields"]),
                text=text.replace("<|","< |"))


def combine(order,source,old=None):
    keys = names(order)
    if not 1<=len(keys)<=31 or old is not None and not old.startswith(ground.HEADER):
        return None
    # No generated text runs on the host. Invalid keys, non-bools or changes
    # to the caller's list invalidate the sweep in the finite worker.
    code = (ground.HEADER+"    checks = audit(xs)\n"
            "    if not isinstance(checks,dict) or set(checks) != set("+repr(keys)+"):\n"
            "        return {}\n")
    if old is not None:
        code += '    checks["kept"] = kept(xs)\n'
    code += "    return checks\n\n"+source
    if old is not None:
        code += "\n\ndef kept(xs):\n"+old.removeprefix(ground.HEADER)
    return code if lab_worker.valid({"probe.py":code},"probe",[]) else None


def narrow(cell,order,files,origin,grid,first,put,infer,dispatch,prompt):
    if not reinvest.fits(cell,[LIMIT],3):
        return first,origin
    msg = request(order,prompt)
    source = msg["start"]+infer("clauses","L1",msg,LIMIT)
    program = combine(order,source,files["probe.py"])
    ref = put("clauses",dict(message=version(msg),audit=source,checker=version(files),
              combined=version(program),axes=version(grid)),origin)
    if not program or not reinvest.fits(cell,[],3):
        return first,ref
    result = dispatch("enumerate","L1",lambda:cell.tool("L1",finite.DEVICE.spec,program,grid),
                      [version(program),version(grid)])
    selected = result["value"]["first"] if result["ok"] else None
    ref = put("intersection",dict(program=ref,result=result,prior=first,selected=selected or first),ref)
    return selected or first,ref
