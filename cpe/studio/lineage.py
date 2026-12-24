"""A per-order, append-only evidence graph in G3. No node can authorize release."""
from dataclasses import dataclass, field

from ..plant import require, version


@dataclass
class Lineage:
    nodes: dict = field(default_factory=dict)
    withdrawals: list = field(default_factory=list)

    def put(self, kind, value, parents=(), *, scope):
        require(scope and len(set(parents)) == len(parents), "invalid dependencies")
        for ref in parents:
            self.get(ref)
        row = dict(kind=kind, value=value, parents=list(parents), scope=scope)
        ref = version(row)
        self.nodes.setdefault(ref, row)
        self.get(ref)
        return ref

    def get(self, ref):
        seen, stack = set(), [ref]
        expired = {r for w in self.withdrawals for r in w["affected"]}
        while stack:
            key = stack.pop()
            if key in seen:
                continue
            require(key in self.nodes and key not in expired, "stale premise")
            row = self.nodes[key]
            require(key == version(row), "changed evidence")
            stack.extend(row["parents"])
            seen.add(key)
        return self.nodes[ref]

    def withdraw(self, ref, why):
        self.get(ref)
        affected = {ref}
        # New nodes can only reference already stored nodes. Do not rely on
        # insertion order after a round-trip through canonical JSON.
        while True:
            n = len(affected)
            affected.update(k for k,r in self.nodes.items() if affected.intersection(r["parents"]))
            if len(affected)==n:
                break
        self.withdrawals.append(dict(premise=ref, reason=why, affected=sorted(affected)))

    def check(self):
        for ref, row in self.nodes.items():
            require(version(row)==ref and all(k in self.nodes for k in row["parents"]), "broken graph")
        # A withdrawn node cannot acquire new descendants.
        other = Lineage(self.nodes)
        for item in self.withdrawals:
            other.withdraw(item["premise"], item["reason"])
        require(other.withdrawals == self.withdrawals, "withdrawal mismatch")
