"""Optional, synchronous NetworkX executor for an approved G2 graph."""
from ..plant import Halt, require


def dependency():
    return "networkx", "3.7"


def check():
    """Reject unexpected providers before NetworkX runs backend discovery."""
    from importlib import metadata, util

    package, release = dependency()
    try:
        dist = metadata.distribution(package)
        require(dist.version == release, "networkx version")
        spec = util.find_spec(package)
        require(spec and spec.origin == str(dist.locate_file("networkx/__init__.py")),
                "networkx origin")
        # The wheel declares one test backend, ignored by NetworkX itself.
        points = metadata.entry_points()
        require(not points.select(group="networkx.backend_info") and all(
            ep.name == "nx_loopback" and
            ep.value == "networkx.classes.tests.dispatch_interface:backend_interface"
            for ep in points.select(group="networkx.backends")), "networkx backend")
        import networkx
    except (ImportError, ValueError) as exc:
        raise Halt("networkx unavailable") from exc
    require(networkx.__version__ == release, "networkx version")
    return networkx


def execute(steps, schedule, visit):
    """Retire a node only after L2 returns successfully from its callback."""
    nx = check()
    pending = nx.DiGraph()
    pending.add_nodes_from(steps)
    pending.add_edges_from((dep, name) for name, step in steps.items() for dep in step["deps"])
    rank = {name: i for i, name in enumerate(schedule)}
    require(len(schedule) == len(rank) and rank.keys() == steps.keys() == set(pending)
            and all(rank[u] < rank[v] for u, v in pending.edges), "networkx graph")
    while pending:
        # G2 breaks ties among nodes whose predecessors have all finished.
        ready = next(nx.topological_generations(pending, backend="networkx"))
        node = min(ready, key=rank.__getitem__)
        visit(node)
        pending.remove_node(node)
