"""Synthetic isolation probe for the optional DSPy runtime. No model or order data."""
import sys

from probe_e7 import events, watch


def probe():
    sys.addaudithook(watch)
    from cpe.generative import plugins, rollouts
    from cpe.plant import require

    plugins.ready(plugins.Selection(optimizer="sample"))
    calls = []

    def generate(i, temperature):
        calls.append(temperature)
        return str(i)

    def reward(i, text):
        require(text == str(i), "candidate")
        return (0.25, 0.75, 0.5)[i]

    winner, scores = rollouts.best("probe", (None, 0.8, 0.35), generate, reward)
    require(calls == [1.0, 0.8, 0.35] and winner == 1 and scores == [0.25, 0.75, 0.5], "trajectory")
    require(not events, str(events))
    print(sys.version.split()[0], "PASS cold DSPy, three rollouts, no Python socket or process-start events")


if __name__ == "__main__":
    probe()
