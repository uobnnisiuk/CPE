"""Bridge between the front journal and two separately sealed Core operations."""
from contextlib import ExitStack
from time import monotonic_ns, time

from cpe.folio import control, memory
from cpe.folio.allocation import decide
from cpe.generative.llama import Local
from cpe.plant import decode, digest, read, require, version
from . import effort

REVIEWER = "management"
WAIT = "AwaitingQA"


def is_folio(item):
    return (item.get("check") or {}).get("kind") == "folio"


def capability(available):
    return dict(kind="folio", title="出典付き引用資料", formats=["JSON"],
                description="設問別に原文を一文ずつ引用し、出典と引用台帳を付けます。",
                limits=["設問1〜6、原文は設問数以上16件まで", "別の管理者による審査と原文の開示同意が必要"],
                blocked=["自由作文・要約", "審査待ちのまま期限到来"] + ([] if available else ["設備が未設定"]))


def examples(base):
    samples = {}
    for key, name, source in (("dossier", "字幕制作の引用資料", "captions-first"),
                              ("remix", "字幕制作の引用資料 · 再編集", "captions-remix")):
        path = base/"e33"/(source+".json")
        raw = read(path)
        samples[key] = dict(name=name, filename=path.name, request=decode(raw)["request"], data=raw)
    return samples


def panel(work, item):
    run = item["runs"][-1]
    root = work/run["root"]
    raw = read(root/"input.json")
    require(item["contract"]["consent"] is True
            and run["contract"] == version(item["contract"])
            and digest(raw) == item["contract"]["draft"]["attachment"]["sha256"], "原文の合意版が一致しません")
    view = control.panel(root, raw, run["seal"])
    require(view["principal"] == item["actor"] and view["ticket"] == run["root"], "審査対象が一致しません")
    return view


def card(work, item):
    view = panel(work, item)
    return dict(id=item["id"], rev=item["rev"], pin=version(item), until=item["runs"][-1]["until"],
                offers=view["offers"], fixed={k: dict(id=v["id"]) for k, v in view["fixed"].items()},
                **view["order"])


def attest(work, item, actor, flags):
    require(actor == REVIEWER and actor != item["actor"] and is_folio(item)
            and item["status"] == WAIT, "独立審査の権限または状態が不正です")
    receipt = decide(panel(work, item), actor, flags)
    item["runs"][-1].update(receipt=receipt, approval=version(receipt), votes=flags)
    item.update(status="Queued")


def publication(parent, item):
    return (parent["actor"] == item["actor"] and parent["status"] == "Accepted"
            and parent.get("share") is True and parent.get("shareable") is True
            and is_folio(parent) and not parent.get("withdrawn")
            and parent["check"]["installation"] == item["check"]["installation"])


def parents(log, item):
    """Called under the journal lock. Do not let additions rewrite an in-flight plan."""
    run = item["runs"][-1]
    if "parents" in run:
        selected = [log.get(i) for i in run["parents"]]
        require(all(publication(p, item) for p in selected), "引用の利用許可が失効しました")
        return selected
    if "eligible" in run:
        eligible = [log.get(i) for i in run["eligible"]]
        return [p for p in eligible if publication(p, item)]
    current = memory.scope(decode(log.load(item["draft"]["attachment"]["sha256"])))
    return [p for p in log.items() if publication(p, item) and
            memory.scope(decode(log.load(p["draft"]["attachment"]["sha256"]))) == current]


def bank(work, item, selected):
    """Rebuild from sealed, accepted first-generation deliveries. Never trust a cache."""
    authority = memory.Bank("front")
    run = item["runs"][-1]
    tokens = {}
    for parent in selected:
        prev, consent = parent["runs"][-1], parent["feedback"][-1]
        root = work/prev["root"]
        raw = read(root/"input.json")
        require(prev["contract"] == version(parent["contract"]) == consent["contract"]
                and prev["result"]["manifest"] == digest(read(root/"runs/job/manifest.json")) == consent["qa"]
                and consent["share"] is True and consent["fit"] and consent["useful"]
                and consent["outcome"] == "accept" and consent["delivery"] == prev["result"]["sha256"]
                and digest(raw) == parent["contract"]["draft"]["attachment"]["sha256"], "親版の不一致")
        tokens[parent["id"]] = authority.add(root, raw, prev["seal"], prev["approval"])
    require(run.get("parents", tokens) == tokens, "引用の承認版が不一致です")
    return authority, tokens


class _OnDemand:
    """Defer Q40 startup until XRI needs to count a real prompt."""
    def __init__(self, stack):
        self.stack = stack
        self.model = Local("q40")
        self.profile = self.model.profile
        self.live = False

    def count(self, message, timeout):
        if not self.live:
            self.stack.enter_context(self.model)
            self.live = True
        return self.model.count(message, timeout)

    def generate(self, *args):
        require(self.live, "inference unavailable")
        return self.model.generate(*args)


def prepare(root, raw, item, selected):
    run = item["runs"][-1]
    authority, tokens = bank(root.parent, item, selected)
    with ExitStack() as stack:
        model = _OnDemand(stack)
        view = control.prepare(root, raw, model, principal=item["actor"], ticket=run["root"],
                               mode="contrast", inherited=authority)
    used = {slot["parent"] for slot in view["fixed"].values()}
    run.update(seal=view["seal"], burden=effort.panel_counts(view), waiting_at=time(),
               parents={k: t for k, t in tokens.items() if t in used},
               effort=decode(read(root/"runs/prepare/summary.json")))
    item.update(status=WAIT, shareable=not used)


def produce(root, raw, item, selected):
    start = monotonic_ns()
    run = item["runs"][-1]
    if "seal" not in run:
        prepare(root, raw, item, selected)
        run["prepare_ns"] = monotonic_ns()-start
        return "prepared"
    authority, _ = bank(root.parent, item, selected)
    seal, expected = run["seal"], run["approval"]
    view = panel(root.parent, item)
    require(decide(view, REVIEWER, run["votes"]) == run["receipt"], "審査記録の不一致")
    result = control.finish(root, raw, seal, run["receipt"], expected, inherited=authority)
    require(control.verify(root, raw, seal, expected, inherited=authority) == result, "最終照合の不一致")
    job = root/"runs/job"
    g1 = digest(read(job/"g1.json"))
    manifest = digest(read(job/"manifest.json"))
    delivered = result["status"] == "Delivered"
    record = {k: result[k] for k in ("status", "calls", "input_tokens", "output_tokens",
                                     "assessments", "reused", "rework", "tools")}
    record.update(kind="folio", g1=g1, manifest=manifest, wall_ns=run["prepare_ns"]+monotonic_ns()-start,
                  filename="delivery.zip", sha256=digest(read(job/"delivery.zip")) if delivered else None,
                  reason="" if delivered else "全問に異なる適合原文を割り当てられませんでした。")
    run.update(result=record, binding=version(dict(contract=run["contract"], g1=g1, manifest=manifest)))
    item.update(status=record["status"], reason=record["reason"])
    return "production"


def delivery(work, raw, item, selected):
    run = item["runs"][-1]
    root = work/run["root"]
    authority, _ = bank(work, item, selected)
    result = control.verify(root, raw, run["seal"], run["approval"], inherited=authority)
    require(result["status"] == "Delivered", "出荷許可がありません")
    return read(root/"runs/job/delivery.zip")
