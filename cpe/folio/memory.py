"""One owner-controlled publication generation. No discovery from user files.

The caller supplies trusted parent pins, publication consent and an exclusive
generation for the duration of each operation. A citation is a proposal for
fresh inspection, never a substitute for approval of the child order.
"""
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from time import time

from ..evidence import documents
from ..plant import Plant, audit, decode, digest, read, require, safe_id, version
from . import control


def _context(order):
    documents.validate(order)
    sources = {s["id"]: version([s["origin"], s["text"]]) for s in order["sources"]}
    # Standalone questions travel independently. Paired comparisons have a
    # positional meaning, so even a change to the other pair invalidates them.
    layout = [order["pairs"], order["sections"]] if "pairs" in order else None
    return version([order["request"], order["title"], sorted(sources.values()), layout]), sources


def _installation(pins):
    pins.check()
    require(pins.hashes == {k: digest(v) for k, v in pins.raw.items()}, "invalid input pins")
    return version({k: v for k, v in pins.hashes.items()
                    if k != "order" and not k.startswith("prepare/")})


def _manifest(root):
    require((root/"runs").is_dir(), "missing parent")
    job = Plant(root).lookup("job")
    require({"delivery.zip", "permit.json", "review.json"} <= audit(job).keys(), "unreleased parent")
    return digest(read(job/"manifest.json"))


@dataclass(frozen=True)
class _Parent:
    root: Path
    meta: dict
    parts: dict
    expires: float | None

    def live(self):
        return self.expires is None or time() < self.expires

    def check(self):
        m = self.meta
        raw = read(self.root/"input.json")
        require(digest(raw) == m["attachment"] and _manifest(self.root) == m["manifest"],
                "changed parent")
        control.panel(self.root, raw, m["seal"])  # STOP, original inputs and code
        require(self.live(), "expired publication")
        return dict(m, expires=self.expires)


class Bank:
    def __init__(self, namespace, epoch=1):
        require(type(namespace) is str and namespace.strip() and type(epoch) is int and epoch > 0,
                "publication scope")
        self._generation = version(["folio-parts-v1", namespace, epoch])
        self._entries = {}
        self._withdrawn = set()

    def add(self, root, raw, seal, expected, *, expires=None):
        """Owner publication of an independently accepted, first-generation order."""
        require(expires is None or (type(expires) in (int, float) and isfinite(expires)
                                    and time() < expires), "publication lifetime")
        root = Path(root).absolute()
        view = control.panel(root, raw, seal)
        require(not view["fixed"], "transitive publication")
        manifest = _manifest(root)
        result = control.verify(root, raw, seal, expected)
        require(result["status"] == "Delivered", "undelivered parent")
        review = decode(read(root/"runs/job/review.json"))
        chosen = control.authorize(view, review, expected)
        require(chosen, "parent qualification")
        order = view["order"]
        scope, sources = _context(order)
        parts = {version(q): sources[ref] for q, ref in zip(order["sections"], chosen, strict=True)}
        meta = dict(generation=self._generation, principal=view["principal"], ticket=view["ticket"],
                    seal=seal, review=expected, manifest=manifest, attachment=digest(raw),
                    scope=scope, installation=_installation(control.inputs(root, raw)))
        token = version(meta)
        require(token not in self._withdrawn and token not in self._entries, "duplicate publication")
        entry = _Parent(root, meta, parts, expires)
        entry.check()
        self._entries[token] = entry
        return token

    def withdraw(self, token):
        require(token in self._entries, "unknown publication")
        self._withdrawn.add(token)
        del self._entries[token]

    def proof(self, token):
        require(token in self._entries, "inactive publication")
        return self._entries[token].check()

    def summary(self):
        return {k: self.proof(k) for k, p in self._entries.items() if p.live()}

    def resolve(self, principal, order, pins):
        safe_id(principal)
        scope, sources = _context(order)
        installation = _installation(pins)
        require(decode(pins.raw["order"]) == order, "unbound order")
        ids = {v: k for k, v in sources.items()}
        questions = {f"q{i}": version(q) for i, q in enumerate(order["sections"], 1)}
        result = {}
        for token, parent in sorted(self._entries.items()):
            m = parent.meta
            if (m["principal"] != principal or m["scope"] != scope or not parent.live()
                    or parent.parts.keys().isdisjoint(questions.values())):
                continue
            require(m["installation"] == installation, "changed installation")
            parent.check()
            for slot, question in questions.items():
                if question not in parent.parts:
                    continue
                source = parent.parts[question]
                cert = version([token, parent.expires, question, source])
                ref = result.setdefault(slot, dict(id=ids[source], certificate=cert, parent=token))
                require(ref["id"] == ids[source], "conflicting qualifications")
        require(len({r["id"] for r in result.values()}) == len(result), "nonexclusive parts")
        return result

    def validate(self, panel, pins):
        current = self.resolve(panel["principal"], panel["order"], pins)
        require(current == panel["fixed"], "stale publication bindings")


def scope(order):
    """Coarse filter only. resolve() still binds the entire parent context."""
    return _context(order)[0]
