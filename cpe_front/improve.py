"""Owner-side adapter to E1 production, the Core IMP comparator and independent QA.

Only an isolated pair of context strategies can be proposed here. The original
meta.experiment is scoped to attempt limits, so it retains its original bounds.
An eligible comparison has no authority to activate a strategy.
"""
from pathlib import Path
import subprocess
import sys

from cpe import line, meta
from cpe.plant import (Guard, Halt, Ledger, MAX_CALLS, Pins, Plant, SECONDS, audit,
                       decode, digest, read, require, version)

ROOT = Path(__file__).resolve().parents[1]
ORDER = ROOT / "examples/ops.json"
GOLD = ROOT / "examples/ops.gold.json"
VERIFIER = ROOT / "verify.py"
BASE = "title-first"
TRIAL = "coverage"


def proposal():
    inputs = Pins(ORDER, GOLD).hashes
    inputs.update({name: digest(read(ROOT/name)) for name in
                   ("verify.py", "cpe/line.py", "cpe/meta.py", "cpe/quality.py",
                    "cpe/equipment.py", "cpe/plant.py", "cpe_front/improve.py")})
    return dict(version="imp-ops/1", inputs=version(inputs),
                hypothesis="件名の手掛かりが少ない票だけ初回から詳細を読み、手直しと設備呼出を減らす。",
                scope="開発票の文脈選択のみ。モデル・検査・試行上限は固定。",
                baseline=BASE, candidate=TRIAL, metric="設備呼出回数と手直し回数",
                threshold="同一注文・納品物一致・両群の独立検査合格、介入ゼロ、呼出減、手直しと復旧の増加なし。",
                budget=f"対照と候補を各1回。各{SECONDS}秒、最大{MAX_CALLS}呼出。独立照合は各15秒以内。",
                isolation="専用試験区画。公開の合成開発票 ops 6件のみ。外部送信なし。",
                stop="停止・版変更・実行異常・未検証時は昇格禁止。")


def _validate(contract):
    require(version(contract) == version(proposal()), "改善契約の範囲または版が一致しません")


def _run(plant, name, strategy):
    plant.check()
    require(strategy in (BASE, TRIAL), "対象外の改善方式です")
    result = line.run(plant, name, ORDER, GOLD, line.Recipe(strategy=strategy))
    plant.check()
    require(result["status"] == "Delivered", "試験注文が出荷に至りませんでした")


def _verified(plant, name, strategy):
    plant.check()
    run = plant.lookup(name)
    manifest = audit(run)
    stats = decode(read(run/"summary.json"))
    require(decode(read(run/"g2.json"))["recipe"] == line.Recipe(strategy=strategy).config(),
            "試験の実行方式が契約と異なります")
    try:
        proc = subprocess.run([sys.executable, "-I", "-B", VERIFIER, run, ORDER, GOLD],
                              capture_output=True, env={}, timeout=15, check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise Halt("独立検証が完了しませんでした") from exc
    proof = decode(proc.stdout)
    require(proof["run"] == name and stats["status"] == "Delivered"
            and proof["calls"] == stats["calls"] and proof["delivery_sha256"] == manifest["delivery.json"]
            and audit(run) == manifest, "試験の独立検証に失敗しました")
    plant.check()
    return dict(strategy=strategy, status=stats["status"], calls=stats["calls"], rework=stats["rework"],
                inferences=stats["inferences"], elapsed_ns=stats["elapsed_ns"], verified=True,
                sha256=proof["delivery_sha256"], manifest=digest(read(run/"manifest.json")))


def _review(plant):
    before = _verified(plant, "control", BASE)
    after = _verified(plant, "shadow", TRIAL)
    review = meta.compare(plant.lookup("control"), plant.lookup("shadow"))
    require(before["manifest"] == review["base_manifest"] and after["manifest"] == review["trial_manifest"],
            "比較中に証跡が変化しました")
    return dict(before=before, after=after, review=review)


def _judge(review):
    a, b = review["baseline"], review["candidate"]
    return (review["comparable"] and review["equivalent"]
            and a["intervention"] == b["intervention"] == 0
            and b["calls"] < a["calls"] and b["rework"] <= a["rework"]
            and b["recoveries"] <= a["recoveries"])


def _effect(approved):
    return dict(action="CanaryEligible" if approved else "Reject", trial="shadow",
                active=line.Recipe().config())


def _check_events(path, hashes, effect):
    # A re-sealed record cannot substitute a chat event for a Core decision.
    expected = [
        ("data", "IMP", "DB", "proposal", dict(sha256=hashes["proposal.json"])),
        ("governance", "GOV", "GOV", "authorized", dict(action="sandbox")),
        ("data", "QA", "DB", "review", dict(sha256=hashes["review.json"])),
        ("governance", "GOV", "GOV", "authorized", dict(action="judge")),
        ("data", "GOV", "DB", "approval", dict(sha256=hashes["approval.json"])),
        ("governance", "GOV", "L3", "authorized", dict(action="stage")),
        ("data", "L3", "DB", "effect", dict(sha256=hashes["effect.json"])),
        ("observation", "L3", "L4", "experiment", effect),
    ]
    rows = [dict(run="imp", seq=i, channel=c, sender=s, to=t, event=e, details=d)
            for i, (c, s, t, e, d) in enumerate(expected, 1)]
    raw = read(path/"events.jsonl")
    require(version([decode(row) for row in raw.splitlines()]) == version(rows), "実験の権限履歴が不正です")
    return digest(raw)


def experiment(root: Path, contract: dict):
    """Caller owns the explicit experiment authorization. No client material is read."""
    _validate(contract)
    plant = Plant(root)
    require(not any(plant.runs.iterdir()), "実験には新しい区画が必要です")
    _run(plant, "control", BASE)
    with plant.lock("worker", False):
        base = plant.lookup("control")
        audit(base)
        require(decode(read(base/"objective.json"))["trials"] >= 1, "実験予算がありません")
        db = Ledger(plant, "imp")
        guard = Guard(db, Pins(ORDER, GOLD))
        db.put("IMP", "proposal", contract)
        with guard.commit("GOV", "sandbox"):
            _validate(contract)
    _run(plant, "shadow", TRIAL)
    with plant.lock("worker", False):
        evidence = _review(plant)
        ref = db.put("QA", "review", evidence)
        with guard.commit("GOV", "judge"):
            approved = _judge(evidence["review"])
            db.put("GOV", "approval", dict(review=ref, approved=approved))
        with guard.commit("L3", "stage"):
            _validate(contract)
            effect = _effect(approved)
            db.put("L3", "effect", effect)
            db.send("observation", "L3", "L4", "experiment", **effect)
            db.seal()
    return verify(root, contract)


def verify(root: Path, contract: dict):
    """Re-read both seals and independently verify both products before each gate."""
    _validate(contract)
    plant = Plant(root)
    with plant.lock("worker", False):
        path = plant.lookup("imp")
        evidence = _review(plant)
        accepted = _judge(evidence["review"])
        effect = _effect(accepted)
        # IMP ledgers have a different inventory from production ledgers.
        expected = {"proposal.json": version(contract), "review.json": version(evidence),
                    "approval.json": version(dict(review=version(evidence), approved=accepted)),
                    "effect.json": version(effect)}
        expected["events.jsonl"] = _check_events(path, expected, effect)
        require(digest(read(path/"manifest.json")) == version(expected) and
                {p.name for p in path.iterdir()} == expected.keys() | {"manifest.json"} and
                all(digest(read(path/k)) == value for k, value in expected.items()), "実験記録が一致しません")
        _validate(contract)
        plant.check()
        return dict(eligible=accepted, action=effect["action"], before=evidence["before"], after=evidence["after"],
                    contract=version(contract), evidence=version(expected),
                    reason="独立検証を通過し、採用判断を待っています" if accepted else "事前の採用条件を満たしません")


def measure(root: Path, strategy: str):
    """Measure the installed strategy on one new lot with the same pinned materials."""
    plant = Plant(root)
    require(not any(plant.runs.iterdir()), "測定には新しい区画が必要です")
    contract = proposal()
    _run(plant, "job", strategy)
    with plant.lock("worker", False):
        result = _verified(plant, "job", strategy)
        _validate(contract)
        return result
