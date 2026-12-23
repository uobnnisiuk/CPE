"""Smoke-test optional adapter startup under the Python audit hook, without a model."""
import sys

events = []


def watch(kind, args):
    if kind.startswith(("socket.", "subprocess.", "os.spawn", "os.exec", "os.fork", "os.system")):
        events.append(kind)


def probe():
    sys.addaudithook(watch)
    from cpe.generative import plugins, aider_edit
    from cpe.plant import require

    choice = plugins.Selection(harness="aider", optimizer="field", graph="networkx")
    plugins.ready(choice)
    turns = iter([None, "accepted"])
    require(plugins.trials(choice, 2, lambda: next(turns)) == "accepted", "driver")
    patch = "    return 0\n=======\n    return a\n>>>>>>> REPLACE"
    require(aider_edit.apply("def f(a):\n    return 0\n", patch) == "def f(a):\n    return a\n", "edit")
    nodes = []
    plan = {"steps": {"a": {"deps": []}, "qa": {"deps": ["a"]}}, "schedule": ["a", "qa"]}
    plugins.run_graph(choice, plan, nodes.append)
    require(nodes == plan["schedule"] and not events, "order or resource events")
    print(sys.version.split()[0], "PASS three adapters from cold import, no Python socket or process-start events")


if __name__ == "__main__":
    probe()
