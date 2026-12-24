"""Read-only folio workload accounting. No raw journal fields reach the result."""
from math import isfinite


PANEL = ("questions", "offers", "checks", "reused", "candidate_chars", "source_chars")


def panel_counts(view):
    """Count one sealed panel, not browser refreshes.

    Text lengths count Unicode code points without UI labels or attribution.
    A quote displayed for two questions counts twice. The source pool counts
    each document once. Inherited quotes remain visible but need no new vote.
    """
    lengths = {s["id"]: len(s["text"]) for s in view["order"]["sources"]}
    rows, fixed = view["offers"], view["fixed"]
    return dict(questions=len(rows), offers=sum(map(len, rows)), reused=len(fixed),
                checks=sum(len(row) for i, row in enumerate(rows, 1) if f"q{i}" not in fixed),
                candidate_chars=sum(lengths[key] for row in rows for key in row),
                source_chars=sum(lengths.values()))


def _wait(counts, start, end, prefix):
    # Submission latency includes time in the queue. It is not active labor time.
    if (all(type(t) in (int, float) and isfinite(t) for t in (start, end))
            and 0 <= start <= end):
        counts[prefix+"timed_sessions"] += 1
        key = "human_wait_ms" if prefix else "review_wait_ms"
        counts[key] = (counts[key] or 0) + round((end-start)*1000)


def measure(items):
    """Aggregate current private journal snapshots, including superseded attempts.

    Runs and deliveries are historical. Acceptance and defects come only from
    client feedback. Blocked includes operational interlocks, veto and STOP.
    A completed vote counts even if the worker later fails. Only human_* dedupes
    an atomic batch. Elapsed times are sums for timestamped sessions only.
    """
    counts = dict.fromkeys(PANEL, 0)
    counts.update(runs=0, panels=0, measured_panels=0, sessions=0, votes=0, negative_votes=0,
                  vetoes=0, rejected=0, expired=0, stopped=0, cancelled=0, blocked=0, pending=0,
                  delivered=0, accepted=0, feedback=0, defects=0, conditional=0, changes=0,
                  fit=0, useful=0, calls=0, input_tokens=0, output_tokens=0, tools=0,
                  timed_sessions=0, review_wait_ms=None, human_sessions=0, human_votes=0,
                  human_negative=0, human_candidate_chars=0, human_source_chars=0,
                  human_timed_sessions=0, human_wait_ms=None)
    groups = set()
    busy_ns = 0
    for item in items:
        if item["role"] != "client" or (item.get("check") or {}).get("kind") != "folio":
            continue
        for f in item.get("feedback", []):
            counts["feedback"] += 1
            counts["accepted"] += f["outcome"] == "accept"
            counts["defects"] += f["outcome"] == "defect"
            counts["conditional"] += f["outcome"] == "conditional"
            counts["changes"] += f["outcome"] == "change"
            counts["fit"] += f["fit"] is True
            counts["useful"] += f["useful"] is True
        for run in item["runs"]:
            counts["runs"] += 1
            result = run.get("result", {})
            status = result.get("status")
            counts["pending"] += status is None
            counts["delivered"] += status == "Delivered"
            counts["cancelled"] += status == "Cancelled"
            counts["blocked"] += status == "Blocked"
            counts["expired"] += status == "Exhausted"
            counts["stopped"] += run.get("stopped") is True or result.get("reason") == "全体停止"
            # Result includes preparation. Count it once even in pre-release snapshots.
            prep = run.get("effort", {})
            for k in ("calls", "tools", "input_tokens", "output_tokens"):
                counts[k] += result.get(k, prep.get(k, 0))
            busy_ns += result.get("wall_ns", run.get("prepare_ns", prep.get("elapsed_ns", 0)))
            panel = run.get("burden", {}) if run.get("seal") else {}
            if run.get("seal"):
                counts["panels"] += 1
                if panel:
                    counts["measured_panels"] += 1
                    for k in PANEL:
                        counts[k] += panel[k]
                else:
                    # Older snapshots have no character counts. Never infer
                    # them by reading an attachment or walking a client's files.
                    counts["reused"] += result.get("reused", 0)

            veto = run.get("veto") is True
            if "votes" not in run and not veto:
                continue
            votes = [b for row in run.get("votes", []) for b in row]
            no = sum(v is False for v in votes)
            counts["sessions"] += 1
            counts["votes"] += len(votes)
            counts["negative_votes"] += no
            counts["vetoes"] += veto
            counts["rejected"] += veto or ("receipt" in run and run["receipt"]["chosen"] is None)
            start, end = run.get("waiting_at"), run.get("reviewed_at")
            _wait(counts, start, end, "")
            batch = run.get("batch")
            if batch:
                if batch["pin"] in groups:
                    continue
                groups.add(batch["pin"])
                start, end = batch.get("ready"), batch.get("at")
            counts["human_sessions"] += 1
            counts["human_votes"] += batch["checks"] if batch else len(votes)
            counts["human_negative"] += batch["negative"] if batch else no
            for k in ("candidate_chars", "source_chars"):
                counts["human_"+k] += batch[k] if batch else panel.get(k, 0)
            _wait(counts, start, end, "human_")
    counts.update(group_count=len(groups), tokens=counts["input_tokens"]+counts["output_tokens"],
                  busy_ms=busy_ns//1_000_000)
    return counts
