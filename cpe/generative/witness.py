"""Audit the dataflow controller without spending any new equipment budget."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from ..plant import Guard, Ledger, Plant, decode, encode, read, require, version
from . import plugins, synthesis
from .equipment import Meter, TEST
from .llama import Local


class Transcript:
    """Read-only order-bound L3 responses, including any transport fault."""
    def __init__(self, profile, events, *, adapter=None):
        self.adapter = adapter or Local()
        self.profile = profile
        self.rows = [e["details"] for e in events if e["event"] == "Inference"]

    def count(self, message, timeout):
        require(self.rows and message == self.rows[0]["message"], "plan context")
        self.current = self.rows.pop(0)
        if "count" not in self.current:
            self.fault()
        return self.current["count"]

    def fault(self):
        from http.client import HTTPException
        # Only the recorded label is reproduced. No import or lookup.
        name = self.current.get("fault")
        require(type(name) is str and name.isidentifier(), "equipment fault name")
        # Meter only records the type name and uses a single recovery policy.
        raise type(name, (HTTPException,), {})()

    def generate(self, message, limit, seed, timeout):
        row = self.current
        require((limit, seed) == (row["maximum"], row["seed"]), "allocation")
        if row["state"] == "fault":
            self.fault()
        response = row["response"]
        require(response["seed"] == seed and response["prompt"] == version(self.adapter.prompt(message)),
                "response binding")
        return response


def normalized(events):
    for event in events:
        if event["event"] in ("Inference", "Tested"):
            del event["details"]["elapsed_ns"]
    return encode(events)


def reconstruct(path, pins, profile, events, stats, specs, g1, b, c, selection):
    """Replay dispatches up to integration. Local test observations are inputs,
    never independent acceptance. verify() separately re-executes the product.
    """
    start, = [i+1 for i, e in enumerate(events) if e["event"] == "g1"]
    end, = [i for i, e in enumerate(events) if e["event"] == "g3"]
    segment = events[start:end-1]
    results = [e["details"]["result"] for e in segment if e["event"] == "Tested"]
    require(events[end-1]["event"] == "authorized" and
            events[end-1]["details"] == {"action": "integrate"}, "integration authority")
    order = decode(pins.raw["order"])
    require(selection.harness in plugins.SYNTHESIS and
            [e["details"] for e in events if e["event"] == "PluginSet"] == [dict(record=b["plugins"])],
            "installation")
    with TemporaryDirectory() as tmp:
        db = Ledger(Plant(Path(tmp)), path.name)
        db.seq = start
        model = Transcript(profile, events)
        meter = Meter(Guard(db, pins), model, stats["seed"], "e5", True)
        for key, device in meter.bank.items.items():
            if device.spec == TEST:
                meter.bank.items[key] = replace(device, run=lambda *_: results.pop(0))
        first, states = {}, {}
        module, lineage, ref = synthesis.run(meter, order, specs, version(g1), states, first, selection)
        states["qa"] = "Accepted"
        replay = [decode(line) for line in read(db.path/"events.jsonl").splitlines()]
        auth = [(e["sender"], e["to"], e["details"]["action"]) for e in replay
                if e["event"] == "authorized"]
        require(not results and not model.rows and normalized(replay) == normalized(segment)
                and ref == version(b) and version(lineage) == version(c["lineage"])
                and read(path/"first.py") == first[order["interface"]["name"]].encode()
                and read(path/"instance.json") == encode(dict(id=path.name, nodes=states, g2=ref)),
                "graph replay")
        meter.totals["tools"] += 1  # QA follows integration
        require(all(stats[k] == v for k, v in meter.totals.items() if not k.endswith("_ns")),
                "graph totals")
        return module, auth
