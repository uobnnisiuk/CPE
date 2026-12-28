"""One disposable Z3 context. Only declarations and assertions reach the parser."""
import ctypes as ct
from itertools import pairwise
import json
import os
from pathlib import Path
import re
import sys


def forms(source):
    """Frame commands without interpreting expressions. Reject quoted syntax."""
    depth = 0
    words = []
    for token in re.findall(r"[()]|[^()\s]+", re.sub(r";[^\r\n]*", "", source)):
        if token == "(":
            depth += 1
            if depth > 48:
                raise ValueError("nesting limit")
        elif not depth:
            raise ValueError("expected parenthesized commands")
        elif token == ")":
            depth -= 1
        words.append(token)
        if depth == 0:
            yield words[1:-1]
            words = []
    if depth:
        raise ValueError("unclosed command")


def constraints(source):
    """Allow a small command vocabulary. Z3 checks syntax, sorts and linearity."""
    operators = set("and or xor not => ite distinct = < > <= >= + - *".split())
    literals = {"(", ")", "true", "false"}
    reserved = operators | literals | set("as let forall exists lambda match par _ Int Bool assert".split())
    commands = list(forms(source))
    if commands[:1] == [["set-logic", "QF_LIA"]]:
        commands.pop(0)
    if commands[-1:] == [["get-model"]]:
        commands.pop()
    if commands[-1:] == [["check-sat"]]:
        commands.pop()
    names = {}
    script = ["(set-logic QF_LIA)"]
    assertions = 0
    for words in commands:
        if len(words) == 3 and words[0] == "declare-const" and words[2] in ("Int", "Bool"):
            name = words[1]
            if (not re.fullmatch("[a-zA-Z_][a-zA-Z0-9_]{0,47}", name) or name in names
                    or name in reserved or len(names) >= 128):
                raise ValueError("use up to 128 distinct simple constant names")
            names[name] = words[2]
        elif words[:1] == ["assert"]:
            for previous, token in pairwise(words):
                # A declared constant can share a spelling with a Z3 extension.
                # Never allow the parser to resolve it as a function call.
                if previous == "(":
                    if token not in operators:
                        raise ValueError("unsupported operator")
                elif (token not in literals and token not in names
                      and not re.fullmatch("-?[0-9]{1,32}", token)):
                    raise ValueError("undeclared name or unsupported expression token")
            assertions += 1
        else:
            raise ValueError("use (declare-const name Int|Bool) and (assert ...) only")
        script.append("(" + " ".join(words) + ")")
    if not assertions:
        raise ValueError("expected an assertion")
    return names, "\n".join(script).encode("ascii")


def library(simple=False):
    z = ct.CDLL("libz3.so.4")
    ptr, text, integer, boolean = ct.c_void_p, ct.c_char_p, ct.c_int, ct.c_bool

    def bind(name, result, *args):
        fn = getattr(z, "Z3_" + name)
        fn.argtypes, fn.restype = args, result

    bind("get_full_version", text)
    bind("mk_config", ptr)
    bind("set_param_value", None, ptr, text, text)
    bind("mk_context", ptr, ptr)
    bind("set_error_handler", None, ptr, ptr)
    bind("get_error_code", integer, ptr)
    bind("get_error_msg", text, ptr, integer)
    if simple:
        bind("mk_simple_solver", ptr, ptr)
        z.Z3_mk_solver = z.Z3_mk_simple_solver
    else:
        bind("mk_solver", ptr, ptr)
    bind("solver_inc_ref", None, ptr, ptr)
    bind("solver_dec_ref", None, ptr, ptr)
    bind("solver_from_string", None, ptr, ptr, text)
    bind("solver_check", integer, ptr, ptr)
    bind("solver_assert", None, ptr, ptr, ptr)
    bind("solver_get_model", ptr, ptr, ptr)
    bind("model_inc_ref", None, ptr, ptr)
    bind("model_dec_ref", None, ptr, ptr)
    bind("mk_string_symbol", ptr, ptr, text)
    bind("mk_int_sort", ptr, ptr)
    bind("mk_bool_sort", ptr, ptr)
    bind("mk_const", ptr, ptr, ptr, ptr)
    bind("model_eval", boolean, ptr, ptr, ptr, boolean, ct.POINTER(ptr))
    bind("get_bool_value", integer, ptr, ptr)
    bind("get_numeral_string", text, ptr, ptr)
    bind("mk_eq", ptr, ptr, ptr, ptr)
    bind("mk_and", ptr, ptr, ct.c_uint, ct.POINTER(ptr))
    bind("mk_not", ptr, ptr, ptr)
    return z


def initialize(z):
    # Use a deterministic Z3 work budget inside the OS CPU and memory limits.
    config = z.Z3_mk_config()
    z.Z3_set_param_value(config, b"rlimit", b"250000")
    ctx = z.Z3_mk_context(config)
    z.Z3_set_error_handler(ctx, None)
    # Initialize native arithmetic support before seccomp. This fixed self-test
    # finishes and its solver is discarded before reading anything from stdin.
    solver = z.Z3_mk_solver(ctx)
    z.Z3_solver_inc_ref(ctx, solver)
    z.Z3_solver_from_string(ctx, solver, b"(set-logic QF_LIA)(declare-const x Int)(assert (= x 0))")
    if z.Z3_get_error_code(ctx) or z.Z3_solver_check(ctx, solver) != 1:
        raise RuntimeError("Z3 startup")
    z.Z3_solver_dec_ref(ctx, solver)
    return ctx


def assignment(z, ctx, solver, names):
    """Complete even unused constants so the blocking clause covers them too."""
    model = z.Z3_solver_get_model(ctx, solver)
    z.Z3_model_inc_ref(ctx, model)
    values, equalities = {}, []
    for name, sort in names.items():
        ty = z.Z3_mk_int_sort(ctx) if sort == "Int" else z.Z3_mk_bool_sort(ctx)
        const = z.Z3_mk_const(ctx, z.Z3_mk_string_symbol(ctx, name.encode()), ty)
        value = ct.c_void_p()
        if not z.Z3_model_eval(ctx, model, const, True, ct.byref(value)):
            raise RuntimeError("incomplete model")
        if sort == "Int":
            number = z.Z3_get_numeral_string(ctx, value)
            if len(number.lstrip(b"-")) > 64:
                raise OverflowError
            values[name] = int(number)
        else:
            values[name] = {1: True, -1: False}[z.Z3_get_bool_value(ctx, value)]
        equalities.append(z.Z3_mk_eq(ctx, const, value))
    z.Z3_model_dec_ref(ctx, model)
    return values, equalities


def observe(z, ctx, source):
    trace = dict(engine="Z3 " + z.Z3_get_full_version().decode(), executions=0)
    try:
        names, script = constraints(source)
    except ValueError as error:
        return dict(trace, status="invalid", reason=str(error))
    solver = z.Z3_mk_solver(ctx)
    z.Z3_solver_inc_ref(ctx, solver)
    z.Z3_solver_from_string(ctx, solver, script)
    error = z.Z3_get_error_code(ctx)
    if error:
        message = z.Z3_get_error_msg(ctx, error).decode("ascii", "replace")
        return dict(trace, status="invalid", reason=message.strip()[:160])
    trace["executions"] += 1
    status = z.Z3_solver_check(ctx, solver)
    if status == -1:
        return dict(trace, status="unsat")
    if status == 0:
        return dict(trace, status="unknown", reason="solver did not decide within budget")
    try:
        values, fixed = assignment(z, ctx, solver, names)
    except OverflowError:
        return dict(trace, status="unknown", reason="model integer exceeds 64 digits")
    trace.update(status="sat", model=values)
    if not fixed:
        return dict(trace, unique=True)
    # Exclude exactly the first assignment, preserving all original assertions.
    same = z.Z3_mk_and(ctx, len(fixed), (ct.c_void_p * len(fixed))(*fixed))
    z.Z3_solver_assert(ctx, solver, z.Z3_mk_not(ctx, same))
    if z.Z3_get_error_code(ctx):
        raise RuntimeError("blocking clause")
    trace["executions"] += 1
    second = z.Z3_solver_check(ctx, solver)
    if second == 0:
        return dict(trace, unique=None, reason="uniqueness undecided")
    if second == -1:
        return dict(trace, unique=True)
    try:
        other, _ = assignment(z, ctx, solver, names)
    except OverflowError:
        return dict(trace, unique=False, reason="alternative integer exceeds 64 digits")
    if other == values:
        raise RuntimeError("repeated assignment")
    return dict(trace, unique=False, alternative=other)


if __name__ == "__main__":
    if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise SystemExit(1)
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from cpe.generative.worker import isolate
    from cpe.studio.smt import MAX_BYTES

    lib = library(sys.argv[1:]==["simple"])
    context = initialize(lib)
    if sys.argv[1:]==["warm-simple"]:
        # E178. Run only the fixed startup equality with the default solver.
        # Reuse its context and work limit. No order has been read yet.
        lib.Z3_mk_simple_solver.argtypes = lib.Z3_mk_solver.argtypes
        lib.Z3_mk_simple_solver.restype = lib.Z3_mk_solver.restype
        lib.Z3_mk_solver = lib.Z3_mk_simple_solver
    raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise SystemExit(1)
    isolate()
    result = observe(lib, context, raw.decode())
    output = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
    if len(output) <= MAX_BYTES:
        os.write(1, output)
        os._exit(0)
    os._exit(1)
