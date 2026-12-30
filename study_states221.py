"""Post-run E220 diagnostic. No exam, production decisions or generated code in-process.

The researcher supplied the reference and the fault hypothesis. The finite graph
emits a count and a full-run *entry bit* each minute. The caller numbers those
bits from 1. Time and past output need not be in the graph for shortest output
disagreement, since both machines consume exactly one minute on each edge.
Only the graphs are exhaustively checked. Their state is not inferred from code.
"""
from collections import deque
from itertools import batched, permutations, product
from pathlib import Path
import sys

from cpe.plant import decode, encode, read, require, version
from cpe.studio import linked_worker


NAMES = ("booked_counts", "full_starts")
ACTIONS = (0, 1, -1, 2, -2, 3, -3)
BOUND = 20
S3 = tuple(permutations((1, 2, 3)))
FIX_ONE = tuple(p for p in S3 if p[0] == 1)
GROUPS = {"labelled": S3[:1], "fix_one": FIX_ONE, "all_labels": S3}
FREE = ((0, 0, 0), False)


def tick(state, action):
    remaining, was_full = state
    left = list(remaining)
    if action > 0:
        left[action - 1] = min(5, left[action - 1] + 3)
    elif action < 0:
        left[-action - 1] = 0
    count = sum(v > 0 for v in left)
    after = tuple(max(0, v - 1) for v in left)
    return (after, count == 3), (count, count == 3 and not was_full)


def step(state, action):
    # Optional second component models the observed b3 guard. It ignores
    # releases of 2 and 3 but still consumes their minute.
    parts = [tick(state[0], action)]
    if len(state) == 2:
        parts.append(tick(state[1], 0 if action < -1 else action))
    return tuple(zip(*parts))


def reports(xs):
    require(len(xs) <= BOUND and all(type(a) is int and a in ACTIONS for a in xs), "kiosk input")
    state = (FREE, FREE)
    rows = [dict(booked_counts=[], full_starts=[]) for _ in state]
    for minute, action in enumerate(xs, 1):
        state, outputs = step(state, action)
        for row, (count, entry) in zip(rows, outputs, strict=True):
            row["booked_counts"].append(count)
            if entry:
                row["full_starts"].append(minute)
    return rows


def rename(a, p):
    return p[a - 1] if a > 0 else -p[-a - 1] if a < 0 else 0


def permute(state, p):
    # p[i-1] is the new name of booth i, shared by both components.
    return tuple((tuple(left[p.index(j)] for j in (1, 2, 3)), full) for left, full in state)


def explore(initial, group):
    """BFS. Keep an actual access word, never splice differently named paths."""
    require(all(permute(initial, p) == initial for p in group), "initial state moved")
    queue = deque([initial])
    paths, edges = {initial: ()}, {}
    seen = {initial}
    while queue:
        s = queue.popleft()
        require(len(paths[s]) < BOUND, "edge cover exceeds order bound")
        # At this concrete representative only permutations fixing s can
        # identify outgoing actions. Sorting times and actions separately fails.
        stabilizer = [p for p in group if permute(s, p) == s]
        used = set()
        for a in ACTIONS:
            if a in used:
                continue
            used.update(rename(a, p) for p in stabilizer)
            t, output = step(s, a)
            edges[s, a] = t, output
            key = min(permute(t, p) for p in group)
            if key not in seen:
                seen.add(key)
                paths[t] = paths[s] + (a,)
                queue.append(t)
    return paths, edges


def violations(edges, p):
    """Check equivariance of the successor and equality of all emissions."""
    return sum(edges.get((permute(s, p), rename(a, p))) != (permute(t, p), out)
               for (s, a), (t, out) in edges.items())


def check_lift(full, reduced, group):
    paths, edges = reduced
    distances = {permute(s, p): len(xs) for s, xs in paths.items() for p in group}
    lifted = {(permute(s, p), rename(a, p)): (permute(t, p), out)
              for (s, a), (t, out) in edges.items() for p in group}
    require(distances == {s: len(xs) for s, xs in full[0].items()}, "state distances changed")
    require(lifted == full[1], "transition cover changed")


def models(initial):
    full = explore(initial, GROUPS["labelled"])
    broken = {p: violations(full[1], p) for p in S3}
    result = dict(noncommuting_edges={"".join(map(str, p)): n for p, n in broken.items()})
    covers = {}
    for name, group in GROUPS.items():
        if any(broken[p] for p in group):
            result[name] = dict(rejected=True)
            continue
        paths, edges = full if len(group) == 1 else explore(initial, group)
        check_lift(full, (paths, edges), group)
        row = result[name] = dict(states=len(paths), edges=len(edges),
                                  max_distance=max(map(len, paths.values())))
        if len(initial) == 1:
            covers[name] = [paths[s] + (a,) for s, a in edges]
        else:
            first = row["shortest"] = {}
            for (s, a), (_, (ref, fault)) in edges.items():
                for i, api in enumerate(NAMES):
                    if ref[i] != fault[i]:
                        first.setdefault(api, paths[s] + (a,))
    return result, covers


def representatives(words, group):
    """First word in each orbit under one consistent renaming of its whole log."""
    seen = set()
    for xs in words:
        if xs not in seen:
            yield xs
            seen.update(tuple(rename(a, p) for a in xs) for p in group)


def merged_prefixes(witness, cover):
    """Find how the labelled reference suite exercised the last witness edge."""
    def before_last(xs):
        state = (FREE, FREE)
        for a in xs[:-1]:
            state, _ = step(state, a)
        return state

    ref, fault = before_last(witness)
    shorter, = [word for word in cover
                if word[-1] == witness[-1] and before_last(word)[0] == ref]
    return dict(witness=witness, cover_word=shorter, before_last_reference=ref,
                before_last_fault=dict(witness=fault, cover_word=before_last(shorter)[1]))


def measure(source, words, component):
    """Each suite actually runs. Missing or malformed observations halt replay."""
    failed = dict.fromkeys(NAMES, 0)
    first, actual = {}, {}
    calls = disagreements = 0
    for batch in batched(words, 8):
        rows = linked_worker.sample(source, dict(names=NAMES, probes=batch))
        calls += 1
        require(type(rows) is list and len(rows) == len(batch), "incomplete observation")
        for xs, row in zip(batch, rows, strict=True):
            require(type(row) is dict and row.keys() == set(NAMES) and
                    all(type(v) is list and all(type(i) is int for i in v) for v in row.values()),
                    "invalid observation")
            actual[xs] = row
            expected = reports(xs)
            disagreements += row != expected[component]
            for api in NAMES:
                if row[api] != expected[0][api]:
                    failed[api] += 1
                    first.setdefault(api, dict(xs=xs, probe=len(actual), worker=calls,
                                               expected=expected[0][api], observed=row[api]))
    stats = dict(workers=calls, probes=len(words), api_calls=len(words) * len(NAMES),
                 input_minutes=sum(map(len, words)), failed_vs_reference=failed,
                 first=first, probes_differing_from_hypothesis=disagreements)
    return stats, actual


def public_words():
    order = decode(read(Path("examples/e220/q1.json")))
    words = {}
    for api in order["api"]:
        for test in api["tests"]:
            xs = tuple(test["args"][0])
            require(reports(xs)[0][api["name"]] == test["expected"], "reference vs public")
            words.setdefault(xs, set()).add(api["name"])
    require(words and all(names == set(NAMES) for names in words.values()), "public coverage")
    return list(words)


def collect():
    reference, covers = models((FREE,))
    pair, _ = models((FREE, FREE))
    witnesses = pair["fix_one"]["shortest"]
    require(witnesses == pair["labelled"]["shortest"], "witnesses changed")
    merged = merged_prefixes(witnesses["full_starts"], covers["labelled"])
    words = [xs for n in range(3) for xs in product(ACTIONS, repeat=n)]
    public = public_words()
    trials = decode(read(Path("records/e220/clock.json")))["trials"]
    implementations = {}
    for component, key in enumerate(("b2", "b3")):
        source = trials[key]["changes"]["after"]["combined"]["text"]
        result = implementations[key] = dict(source=version(source), through_two={}, edge_cover={})
        result["public"], _ = measure(source, public, component)
        for name, group in GROUPS.items():
            subset = list(representatives(words, group))
            stats, observed = measure(source, subset, component)
            if name == "labelled":
                complete = observed
            require(all(complete[xs] == row for xs, row in observed.items()), "replay drift")
            # Compare the predictions from one representative per orbit with
            # real measurements of every member. Valid only through depth two.
            inferred = {tuple(rename(a, p) for a in xs): row
                        for xs, row in observed.items() for p in group}
            require(inferred.keys() == complete.keys(), "incomplete orbit expansion")
            stats["wrong_expansions"] = sum(inferred[xs] != complete[xs] for xs in words)
            result["through_two"][name] = stats
            result["edge_cover"][name], tested = measure(source, covers[name], component)
            if name == "labelled":
                result["cover_word_output"] = tested[merged["cover_word"]]
        result["replay"], observed = measure(source, list(witnesses.values()), component)
        result["witness_outputs"] = {api: observed[xs] for api, xs in witnesses.items()}
    return dict(order="examples/e220/q1.json", bound=BOUND, reference=reference,
                full_starts_merged_prefixes=merged,
                reference_x_ignore_release_2_3=pair, combined_after=implementations)


if __name__ == "__main__":
    sys.stdout.buffer.write(encode(collect()))
