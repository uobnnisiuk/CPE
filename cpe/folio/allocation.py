"""Select only independently qualified parts, preserving exclusive dependencies."""
from itertools import product

from ..plant import require, safe_id, version


def assign(offers, flags):
    require(type(offers) is list and 1 <= len(offers) <= 6
            and type(flags) is list and len(flags) == len(offers), "review dimensions")
    options = []
    for row, votes in zip(offers, flags):
        require(type(row) is list and 1 <= len(row) <= 3
                and all(type(v) is str and v for v in row) and len(set(row)) == len(row)
                and type(votes) is list and len(votes) == len(row)
                and all(type(b) is bool for b in votes), "incomplete assessment")
        options.append([(i, v) for i, v in enumerate(row) if votes[i]])
    # Joint allocation: an early preferred option may be the only option for another slot.
    feasible = ((sum(indices), indices, choices) for combination in product(*options)
                for indices, choices in [tuple(zip(*combination))]
                if len(set(choices)) == len(choices))
    best = min(feasible, default=None)
    return list(best[2]) if best else None


def decide(panel, reviewer, flags):
    """Authority boundary. The caller supplies identity; there is no write-in answer."""
    require(safe_id(reviewer) != panel["principal"], "independent reviewer required")
    return dict(version=1, seal=panel["seal"], reviewer=reviewer,
                decisions=sum(map(len, panel["offers"])), chosen=assign(panel["offers"], flags))


def authorize(panel, receipt, expected):
    require(version(receipt) == expected and receipt.keys() == {
        "seal", "version", "reviewer", "decisions", "chosen"}
        and receipt["version"] == 1 and receipt["seal"] == panel["seal"]
        and safe_id(receipt["reviewer"]) != panel["principal"]
        and receipt["decisions"] == sum(map(len, panel["offers"])), "wrong approval")
    choice = receipt["chosen"]
    if choice is not None:
        require(type(choice) is list and len(choice) == len(panel["offers"]) == len(set(choice))
                and all(v in row for v, row in zip(choice, panel["offers"])), "outside offer")
    return choice
