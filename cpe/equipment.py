"""Shared CPU adapter. Only fixed operations, no shell or model-selected path."""
from collections import Counter
from math import log
import subprocess
import sys
import time

from .plant import HERE, TEAMS, Halt, decode, encode, require, version

LABELS = {
    "L1": set(TEAMS), "L2": {"reuse", "build"}, "L3": {"serial", "parallel"},
    "L4": {"fund", "hold"}, "QA": {"review", "routine"}, "IMP": {"trial", "defer"},
}
DEVICES = {"infer": "multinomial-nb-v1", "pack": "queue-v1",
           "inspect": "inspector-v1", "local": "margin-v1"}


def grams(text):
    return [text[i:i+2] for i in range(len(text)-1)]


class Classifier:
    """Fit multinomial NB with add-one smoothing. Never gets the acceptance key."""
    def __init__(self, corpus):
        require(corpus.keys() == LABELS.keys(), "model roles")
        self.tables = {}
        for role, classes in corpus.items():
            require(classes.keys() == LABELS[role], "model scope")
            counts = {c: Counter(g for doc in docs for g in grams(doc))
                      for c, docs in classes.items()}
            vocab = set().union(*counts.values())
            priors = {c: log(len(docs)/sum(map(len, classes.values())))
                      for c, docs in classes.items()}
            self.tables[role] = counts, vocab, priors

    def predict(self, role, text):
        counts, vocab, priors = self.tables[role]
        features = [g for g in grams(text) if g in vocab]
        scores = {}
        for label, hist in counts.items():
            denominator = hist.total() + len(vocab)
            scores[label] = priors[label] + sum(log((hist[g]+1)/denominator)
                                                for g in features)
        a, b = sorted(scores, key=scores.get, reverse=True)[:2]
        return dict(label=a, known=len(features), margin=round(scores[a]-scores[b], 6))


def pack(batch, rows):
    queues = []
    for team in TEAMS:
        items = sorted((r["ticket"] for r in rows if r["team"] == team),
                       key=lambda t: (-t["minutes"], t["id"]))
        queues.append(dict(team=team, minutes=sum(t["minutes"] for t in items), tickets=items))
    return dict(batch=batch, queues=queues)


def local(answer):
    if answer["known"] < 2 or answer["margin"] < 1:
        return "weak-signal"
    return None


def inspect(request):
    result = subprocess.run([sys.executable, "-I", "-B", str(HERE / "inspector.py")],
                            input=encode(request), capture_output=True,
                            check=True, timeout=4, env={})
    return decode(result.stdout)


class XRI:
    def __init__(self, guard, corpus):
        self.guard = guard
        self.model = Classifier(corpus)
        self.inferences = self.characters = 0
        self.devices = {"pack": pack, "local": local, "inspect": inspect,
                        "infer": self.model.predict}

    def request(self, actor, op, *args):
        if op == "infer":
            require(actor in LABELS and len(args) == 1 and type(args[0]) is str
                    and 1 <= len(args[0]) <= 402, "inference scope")
            args = (actor, *args)
        else:
            require((actor, op) in {("L1", "pack"), ("L1", "local"), ("QA", "inspect")},
                    "tool denied")
        self.guard.charge(actor, op)
        if op == "infer":
            self.inferences += 1
            self.characters += len(args[1])
        started = time.monotonic_ns()
        info = dict(device=DEVICES[op], call=self.guard.calls, input=version(args))
        try:
            result = self.devices[op](*args)
            if op == "infer":
                require(result["label"] in LABELS[actor], "proposal outside role")
                info["proposal"] = result
            info.update(state="ok", output=version(result))
            return result
        except (OSError, subprocess.SubprocessError, TimeoutError, ValueError) as exc:
            info.update(state="unavailable", error=type(exc).__name__)
            raise TimeoutError(op) from exc
        finally:
            self.guard.db.send("observation", "XRI", actor, op,
                               elapsed_ns=time.monotonic_ns()-started, **info)

    def propose(self, actor, context):
        return self.request(actor, "infer", context)["label"]
