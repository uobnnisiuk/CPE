"""E39. Exercise the client command path. No private tests in this program."""
from base64 import b64encode
from contextlib import contextmanager
import os
from pathlib import Path
import sys
from time import monotonic_ns
from unittest.mock import patch

from cpe.plant import Halt, decode, digest, read, require, save_new, encode, version
from cpe_front import qualification as q
from cpe_front.service import Service

ORDERS = Path(__file__).resolve().parent/"examples/e38"
CLIENT = ("trial", "client")


def command(item, op, **kwargs):
    params = {k: item[k] for k in ("id", "rev", "pin")} if item else {}
    return dict(v=1, op=op, **params, **kwargs)


def act(app, item, op, **kwargs):
    return app.action(*CLIENT, command(item, op, **kwargs))["case"]


def check(app, key, raw, suffix=".json"):
    order = act(app, None, "new")
    item = act(app, order, "upload", filename=key+suffix, data=b64encode(raw).decode())
    request = decode(raw)["request"]
    item = act(app, item, "save", fields=dict(goal=request, request=request, seconds=150))
    return act(app, item, "check")


def run(app, key, installed, equipment, out):
    begin = monotonic_ns()
    raw = read(ORDERS/(key+".json"))
    item = check(app, key, raw)
    record = dict(task=key, installed=installed, equipment=equipment, status=item["status"],
                  product=None, manifest=None, preflight_ns=monotonic_ns()-begin, actions=4)
    if item["status"] == "Draft":
        try:
            act(app, item, "go")
        except Halt:
            record.update(refusal=item["reason"], elapsed_ns=monotonic_ns()-begin, rejected_go=True)
            return record
        raise ValueError("accepted unconfirmed order")
    require("authority" not in item["check"] and "追加12例" in "".join(item["check"]["criteria"]),
            "qualification not shown")
    order = act(app, item, "go")
    app.pool.submit(lambda: None).result(timeout=170)
    item = app.state(*CLIENT, order["id"])["case"]
    require(item["status"] == "Delivered", item["reason"])
    _, product = app.download(*CLIENT, order["id"], 1)
    save_new(out/(key+".zip"), product)
    with app.log.transaction():
        frozen = app.log.get(item["id"])
    run = frozen["runs"][0]
    room = app.work/run["root"]
    authority = frozen["contract"]["requirements"]["authority"]
    require(run["contract"] == version(frozen["contract"]) and
            digest(read(room/"route.json")) == authority["plan"]
            and digest(read(room/"assurance.json")) == authority["assurance"]
            and digest(product) == run["result"]["sha256"], "revision drift")
    record.update(product=digest(product), manifest=run["result"]["manifest"], g1=run["result"]["g1"],
                  status=item["status"], plan=authority["plan"], actions=6,
                  calls=run["result"]["calls"], input_tokens=run["result"]["input_tokens"],
                  output_tokens=run["result"]["output_tokens"], elapsed_ns=monotonic_ns()-begin)
    return record


@contextmanager
def site(path, book, equipment):
    with patch.dict(os.environ):
        for var in (q.BOOK, q.APPROVAL):
            os.environ.pop(var, None)
        if book:
            os.environ.update({q.BOOK: str(book), q.APPROVAL: digest(read(book))})
        if not equipment:
            for var in ("E4_SERVER", "E9_Q40"):
                os.environ.pop(var, None)
        app = Service(path)
        try:
            yield app
        finally:
            app.close()


def main(base):
    base.mkdir(mode=0o700)
    out = base/"products"
    out.mkdir()
    book = base/"qualifications.json"
    names = [r["key"] for r in decode(read(ORDERS/"manifest.json"))["orders"]]
    begin = monotonic_ns()
    save_new(book, q.build((read(ORDERS/(k+".json")), read(ORDERS/"checks"/(k+".json"))) for k in names))
    build_ns = monotonic_ns()-begin
    trials = []
    for label, catalog, equipment, keys in (("default", None, False, names),
                                             ("cold", book, False, names),
                                             ("online", book, True, ["scoreline"])):
        with site(base/label, catalog, equipment) as app:
            for key in keys:
                result = run(app, key, catalog is not None, equipment, out)
                print(label, key, result["status"], result["elapsed_ns"], flush=True)
                trials.append(result)
    save_new(out/"summary.json", encode(dict(edition=digest(read(book)), build_ns=build_ns, trials=trials)))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
