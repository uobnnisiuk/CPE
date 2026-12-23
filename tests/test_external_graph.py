"""Local adapter tests, independent of inference, work contracts and QA."""
from importlib import metadata
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from cpe.generative import external_graph as graph
from cpe.plant import Halt


ROOT = Path(__file__).resolve().parents[1]
STEPS = dict(a=dict(deps=[]), x=dict(deps=[]), qa=dict(deps=["join"]),
             join=dict(deps=["a", "z"]), z=dict(deps=["x"]))
ORDER = ["x", "z", "a", "join", "qa"]


def installed():
    name, release = graph.dependency()
    try:
        return metadata.version(name) == release
    except metadata.PackageNotFoundError:
        return False


class OptionalGraph(unittest.TestCase):
    def test_default_import_without_site_packages(self):
        subprocess.run([sys.executable, "-BES", "-c", """
import sys
from cpe.generative import external_graph as graph
from cpe.plant import Halt
assert graph.dependency() == ("networkx", "3.7")
assert "networkx" not in sys.modules
try:
    graph.execute({"qa": {"deps": []}}, ["qa"], sys.exit)
except Halt as exc:
    assert str(exc) == "networkx unavailable"
else:
    raise AssertionError("silent fallback")
"""], cwd=ROOT, check=True)

    def test_version_mismatch(self):
        with patch.object(metadata, "distribution") as dist:
            dist.return_value.version = "3.6"
            with self.assertRaisesRegex(Halt, "version"):
                graph.check()


@unittest.skipUnless(installed(), "optional networkx==3.7")
class NetworkXGraph(unittest.TestCase):
    def test_foreign_backends_blocked_before_loading(self):
        for group in ("networkx.backends", "networkx.backend_info"):
            ep = metadata.EntryPoint(name="other", value="other:load", group=group)
            with patch.object(metadata, "entry_points", return_value=metadata.EntryPoints([ep])):
                with self.assertRaisesRegex(Halt, "backend"):
                    graph.check()

    def test_ready_set_recomputed_after_success(self):
        nx = graph.check()
        generations = nx.topological_generations
        ready, visits = [], []

        def observe(pending, **kwargs):
            batch = next(generations(pending, **kwargs))
            ready.append(set(batch))
            yield batch

        with patch.object(nx, "topological_generations", observe):
            graph.execute(STEPS, ORDER, visits.append)
        self.assertEqual(visits, ORDER)
        self.assertEqual(ready, [{"a", "x"}, {"a", "z"}, {"a"}, {"join"}, {"qa"}])

    def test_no_retry_or_release_on_failure(self):
        visits = []
        failure = Halt("work stopped", "Exhausted")

        def visit(node):
            visits.append(node)
            if node == "z":
                raise failure

        with self.assertRaises(Halt) as caught:
            graph.execute(STEPS, ORDER, visit)
        self.assertIs(caught.exception, failure)
        self.assertEqual(visits, ["x", "z"])

    def test_invalid_schedule_or_dependency_before_any_work(self):
        for steps, order in [(STEPS, ORDER[:-1]), (STEPS, ORDER + ["qa"]),
                             (STEPS, ["z", "x", *ORDER[2:]]),
                             (dict(STEPS, x=dict(deps=["z"])), ORDER),
                             (dict(STEPS, x=dict(deps=["unknown"])), ORDER)]:
            with self.assertRaisesRegex(Halt, "graph"):
                graph.execute(steps, order, self.fail)

    def test_fresh_import_and_execution_without_socket_or_process_events(self):
        subprocess.run([sys.executable, "-BEs", "-c", """
import sys
events = []
def observe(event, args):
    if event.startswith(("socket.", "subprocess.", "os.spawn", "os.exec", "os.fork", "os.system")):
        events.append(event)
sys.addaudithook(observe)
from cpe.generative import external_graph as graph
steps = {"unit": {"deps": []}, "qa": {"deps": ["unit"]}}
graph.execute(steps, list(steps), lambda node: None)
assert not events, events
"""], cwd=ROOT, check=True)
