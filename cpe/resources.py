"""XRI selection on a trusted, installation-owned equipment inventory."""
from collections import Counter
from dataclasses import asdict, dataclass
from typing import Callable

from .plant import MAX_CALLS, require


@dataclass(frozen=True)
class Need:
    operation: str
    kind: str
    io: str
    quality: str
    domain: str  # independence group


@dataclass(frozen=True)
class Device:
    identity: str  # includes implementation revision
    spec: Need
    roles: frozenset[str]
    run: Callable
    capacity: int = MAX_CALLS
    cost: int = 1  # fixed call units in this installation
    online: bool = True

    def accepts(self, need, actor, used, budget):
        return (self.spec == need and actor in self.roles and self.online
                and self.cost == 1 and self.cost <= budget and used < self.capacity)


class Bank:
    """One reservation per synchronous dispatch. No transfer of control authority."""
    def __init__(self, devices, offline=()):
        self.items = {d.identity: d for d in devices}
        require(len(self.items) == len(devices), "duplicate device")
        self.offline = frozenset(offline)
        require(self.offline <= self.items.keys(), "unknown device")
        self.used = Counter()

    def eligible(self, need, actor, budget):
        return tuple(k for k, d in self.items.items() if k not in self.offline
                     and d.accepts(need, actor, self.used[k], budget))

    def allocate(self, guard, need, actor, selected=None):
        choices = self.eligible(need, actor, MAX_CALLS - guard.calls)
        require(choices and (selected is None or selected in choices), "no qualified equipment")
        key = selected or choices[0]
        guard.charge(actor, need.operation)
        self.used[key] += 1
        return self.items[key]

    def inventory(self):
        return [dict(id=k, **asdict(d.spec), roles=sorted(d.roles), cost=d.cost,
                     capacity=d.capacity, available=d.online and k not in self.offline)
                for k, d in self.items.items()]
