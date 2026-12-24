"""E31 protocol v1. No model output is parsed by the command decoder."""
from collections import Counter
from datetime import datetime
from pathlib import Path
from time import time

from cpe.plant import Halt, digest, read, require, version
from . import core, improve

CLIENT = {"withdraw", "go", "sample", "upload", "review", "change", "cancel", "future"}
OWNER = {"batch", "veto", "attest", "experiment", "adopt", "reject", "apply", "measure", "rollback", "stop", "resume"}
BOTH = {"new", "save", "check", "chat", "use"}
DECISIONS = OWNER | {"withdraw", "go", "review", "change", "cancel"}
BUSY = {"Queued", "Running", "Checking", "Experiment", "Measuring", "Restoring"}


def text(value, limit=500, empty=False):
    require(type(value) is str and len(value) <= limit and (empty or value.strip())
            and all(c.isprintable() or c in "\n　" for c in value), "文字数・入力内容をご確認ください")
    return value.strip()


def edit(item, patch):
    require(item["status"] in ("Draft", "Ready") and type(patch) is dict, "編集できません")
    keys = {"goal", "note"}
    if item["role"] == "client":
        keys.update(("request", "excluded", "assumptions", "open", "seconds", "deadline"))
    require(patch.keys() <= keys, "編集範囲外です")
    for k, v in patch.items():
        if k == "seconds":
            require(type(v) is int and 1 <= v <= 600, "予算は1〜600秒です")
        else:
            v = text(v, empty=True)
        item["draft"][k] = v
    item.update(status="Draft", check=None, reason="")


def deadline(value):
    if not value:
        return None
    try:
        when = datetime.fromisoformat(value)
        require(when.tzinfo is not None, "期限のタイムゾーンが必要です")
        return when.timestamp()
    except (OSError, ValueError, OverflowError):
        raise Halt("期限の入力が不正です") from None


def installation():
    """Bind preflight to the trusted implementation, including the adapter."""
    here = Path(__file__).resolve().parent
    paths = [*sorted(here.glob("*.py")), *sorted((here/"static").glob("*")), core.EXAMPLES/"ops.json"]
    paths += [here.parent/"verify.py", here.parent/"cpe"/"training.json", *sorted(core.EXAMPLES.glob("*.gold.json"))]
    paths.extend(sorted((core.EXAMPLES/"e33").glob("captions-*.json")))
    paths.extend(sorted((here.parent/"cpe").rglob("*.py")))
    return version({str(p.relative_to(here.parent)): digest(read(p)) for p in paths})


def assess(item, store, site):
    d = item["draft"]
    require(not site["stopped"], "停止中です")
    require(d["goal"], "目的を入力してください")
    if item["role"] == "owner":
        require(site["active"] is None and site["strategy"] == "title-first", "現在の施策を先に切り戻してください")
        require(item["facts"]["trials"] > 0, "先に生産実績を取得してください")
        require(version(d["trial"]) == version(improve.proposal()), "実験条件が変更されました")
        return dict(criteria=[d["trial"]["threshold"]], facts=version(item["facts"]),
                    generation=site["generation"], installation=installation())
    require(not d["open"], "未決事項を解決してから再確認してください")
    file = d["attachment"]
    require(file, "資料を添付してください")
    spec = core.check(d["request"], file["name"], store.load(file["sha256"]))
    require(d["seconds"] >= spec["seconds"], f'最低{spec["seconds"]}秒の予算枠が必要です')
    due = deadline(d["deadline"])
    require(due is None or due-time() >= d["seconds"], "予算枠より先の期限を設定してください")
    installed = installation()
    if site["active"] and spec["kind"] == "tickets":
        active = store.get(site["active"])
        require(active["contract"]["requirements"]["installation"] == installed
                and active["contract"]["draft"]["trial"]["candidate"] == site["strategy"]
                and active["generation"] == site["generation"], "反映済み設定の承認版と一致しません")
    return dict(**spec, generation=site["generation"], installation=installed)


def summarize(items):
    """Aggregate sealed observations only. Never return file, draft, identity or review text."""
    jobs = sorted((x for x in items if x["role"] == "client"), key=lambda x: x["id"])
    runs = [r for x in jobs for r in x["runs"] if "result" in r]
    results = [r["result"] for r in runs]
    feedback = [f for j in jobs for f in j["feedback"]]
    counts = Counter(r["status"] for r in results)
    return dict(protocol=1, trials=len(runs), delivered=counts["Delivered"], outcomes=dict(counts),
                calls=sum(r.get("calls", 0) for r in results), rework=sum(r.get("rework", 0) for r in results),
                tokens=sum(r.get("input_tokens", 0)+r.get("output_tokens", 0) for r in results),
                busy_ms=sum(r.get("wall_ns", 0) for r in results)//1_000_000,
                reviews=len(feedback), accepted=dict(Counter(f["outcome"] for f in feedback)),
                fit=sum(f["fit"] for f in feedback), useful=sum(f["useful"] for f in feedback),
                satisfaction=round(sum(f["score"] for f in feedback)/len(feedback), 2) if feedback else None,
                citation_checks=sum(r.get("assessments", 0) for r in results),
                citation_reuse=sum(r.get("reused", 0) for r in results if r["kind"] == "folio"),
                kinds=dict(Counter(r["kind"] for r in results)),
                source=version([version(r) for r in results]+[version(f) for f in feedback]))


def freeze(item, site, actor):
    return dict(protocol=1, id=item["id"], at=time(), actor=actor, role=item["role"],
                revision=item["rev"], draft=item["draft"], requirements=item["check"],
                parent=item.get("parent"), deployment=dict(generation=site["generation"],
                                                           strategy=site["strategy"]))


def feedback(item, actor, body):
    require(item["status"] == "Delivered", "検収できる納品がありません")
    outcome = body["outcome"]
    require(outcome in ("accept", "conditional", "defect", "change")
            and type(body["fit"]) is bool and type(body["useful"]) is bool
            and type(body["score"]) is int and 1 <= body["score"] <= 5, "検収内容を確認してください")
    require((outcome not in ("defect", "accept")) or (body["fit"] == (outcome == "accept")), "適合性を確認してください")
    result = item["runs"][-1]["result"]
    return dict(protocol=1, actor=actor, role="client", at=time(), outcome=outcome, fit=body["fit"],
                useful=body["useful"], score=body["score"], note=text(body["note"], empty=outcome == "accept"),
                contract=version(item["contract"]), revision=len(item["runs"]), delivery=result["sha256"],
                qa=result["manifest"])


def public(item, journal):
    exposed = {k: v for k, v in item.items() if k not in ("path", "contract", "runs", "thinking")}
    exposed.update(pin=version(item), thinking=bool(item.get("thinking")))
    if "contract" in item:
        exposed["frozen"] = version(item["contract"])
    if item["role"] == "client":
        if item["check"]:
            exposed["check"] = {k: v for k, v in item["check"].items() if k not in ("installation", "authority")}
        exposed["runs"] = []
        for run in item["runs"]:
            result = run.get("result", {})
            exposed["runs"].append({k: result[k] for k in ("status", "sha256", "calls", "filename", "assessments", "reused",
                "input_tokens", "output_tokens", "wall_ns", "rework") if k in result})
    exposed["history"] = [{k: row[k] for k in ("action", "role", "at", "actor", "decision")}
                          for row in journal.history(item["id"]) if row["decision"] or row["role"] == "core"]
    return exposed
