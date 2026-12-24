"""E31 console orchestration. Identity is supplied by the trusted session boundary."""
import base64
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from secrets import token_hex
from time import time, monotonic_ns
from threading import Lock, Timer

from cpe.plant import Halt, Plant, digest, folder, require, safe_id, version
from . import qualification, advice, contracts as ct, core, effort, folio, improve, joint
from .store import Journal, confirm


def key():
    return "r-"+token_hex(8)


def fresh(actor, role):
    draft = dict(goal="", note="")
    if role == "client":
        draft.update(request="", excluded="", assumptions="", open="", seconds=120,
                     deadline="", future=[], attachment=None)
    else:
        draft.update(trial=improve.proposal())
    return dict(id=key(), rev=0, actor=actor, role=role, status="Draft", draft=draft, check=None,
                chat=[], reason="", runs=[], feedback=[])


def accessible(item, actor, role):
    return item["role"] == role and (role == "owner" or item["actor"] == actor)


def busy(item):
    return item.get("thinking") or item["status"] in ct.BUSY


def halt_job(item, reason, status="Blocked"):
    if item.pop("thinking", None):
        item["chat"].append(dict(who="system", text=reason))
    else:
        if item["role"] == "client":
            run = item["runs"][-1]
            effort = run.get("effort", {})
            run["result"] = dict(status=status, reason=reason, kind=item["check"]["kind"],
                                 wall_ns=run.get("prepare_ns", 0),
                                 **{k: effort[k] for k in ("calls", "input_tokens", "output_tokens") if k in effort})
        elif item["status"] == "Measuring":
            status = "Active"
        elif item["status"] == "Restoring":
            status = "RolledBack"
        item.update(status=status, reason=reason)
    item.pop("path", None)


class _Workers:
    """Two serial queues at most. Only reviewed routes without an LLM may leave the main queue."""
    SHEETS = frozenset({"group_sum", "metrics", "comparison", "selection", "investigation", "maintenance"})

    def __init__(self, lanes):
        self.lock = Lock()
        self.main = ThreadPoolExecutor(max_workers=1)
        self.sheets = ThreadPoolExecutor(max_workers=1) if lanes else None

    def lane(self, item):
        # GO and defect retries both use the frozen, installation-checked contract.
        # Chat on the very same order still needs the single inference slot.
        if (self.sheets and item["role"] == "client" and item["status"] == "Queued"
                and not item.get("thinking")):
            spec = item["contract"]["requirements"]
            if (spec == item["check"] and spec.get("profile") in self.SHEETS
                    and spec.get("kind") == core._kind(spec["profile"])):
                return "sheets"
            if (spec == item["check"] and spec.get("profile") == spec.get("kind") == "software"
                    and spec.get("authority", {}).get("requires_model") is False):
                return "sheets"
        return "main"

    def dispatch(self, work, item):
        with self.lock:
            lane = self.lane(item)
            worker = self.sheets if lane == "sheets" else self.main
            worker.submit(work, item["id"], item["path"], lane)

    def submit(self, fn, *args, **kwargs):
        """A service-wide fence for maintenance and tests. Invoke fn exactly once."""
        with self.lock:
            if self.sheets is None:
                return self.main.submit(fn, *args, **kwargs)
            ready = self.sheets.submit(lambda: None)

            def joined():
                ready.result()
                return fn(*args, **kwargs)

            fence = self.main.submit(joined)
            self.sheets.submit(fence.result)
            return fence

    def shutdown(self, wait=True, *, cancel_futures=False):
        self.main.shutdown(wait=wait, cancel_futures=cancel_futures)
        if self.sheets:
            self.sheets.shutdown(wait=wait, cancel_futures=cancel_futures)


class Service:
    """One private installation, one new Core Plant per attempt."""
    def __init__(self, root, *, lanes=True):
        require(type(lanes) is bool, "実行方式が不正です")
        qualification.prime()
        self.log = Journal(root)
        self.work = folder(root/"jobs")
        self.pool = _Workers(lanes)
        self.closing = False
        with self.log.transaction():
            # Never infer a missed human decision or dispatch an interrupted command twice.
            for item in self.log.items():
                if busy(item):
                    halt_job(item, "前回の運転が中断されました。未確定物は隔離されています。")
                    self.log.append(item, "system", "core", "interrupt")

    def close(self):
        if self.closing:
            return
        with self.log.transaction():
            self.closing = True
        self.pool.shutdown(wait=True)
        self.log.db.close()

    def state(self, actor, role, ident=None):
        require(role in ("client", "owner"), "権限がありません")
        with self.log.transaction():
            site = self.log.get("site")
            all_items = self.log.items()
            cases = []
            for item in all_items:
                if item["status"] != folio.WAIT:
                    continue
                try:
                    self._deadline(item)
                    require(item["check"]["installation"] == ct.installation(), "審査対象の版変更")
                    folio.parents(self.log, item)
                    if actor == folio.REVIEWER and role == "owner":
                        cases.append((item["actor"], folio.card(self.work, item)))
                except (Halt, *core.FAULTS) as exc:
                    expired = isinstance(exc, Halt) and exc.status == "Exhausted"
                    self._interrupt(item, "期限を超えました" if expired else "審査対象が失効しました",
                                    "Exhausted" if expired else "Blocked")
                    self.log.append(item, "worker", "core", "interlock")
            allowed = [i for i in all_items if accessible(i, actor, role)]
            summaries = [dict(id=i["id"], title=i["draft"]["goal"][:40], status=i["status"]) for i in allowed]
            chosen = None
            if ident:
                chosen = next((i for i in allowed if i["id"] == ident), None)
                require(chosen, "対象を参照できません")
            elif allowed:
                chosen = allowed[0]
            data = dict(protocol=1, threads=summaries, case=ct.public(chosen, self.log) if chosen else None,
                        site=dict(stopped=site["stopped"]), ai=advice.available())
            if role == "owner":
                if actor == folio.REVIEWER:
                    data.update(rubrics=[c for _, c in cases], batches=joint.cards(cases))
                data["effort"] = effort.measure(all_items)
                data.update(site=dict(site, pin=version(site)), stats=ct.summarize(all_items))
            else:
                samples = core.examples() | folio.examples(core.EXAMPLES)
                data.update(catalog=core.catalog()+[folio.capability(core._available())],
                            samples={k: v["name"] for k, v in samples.items()})
            return data

    def action(self, actor, role, body):
        require(type(body) is dict and type(body.get("v")) is int and body["v"] == 1
                and type(body.get("op")) is str, "契約版または操作が不正です")
        op = body["op"]
        require(role in ("client", "owner") and op in ct.BOTH | (ct.CLIENT if role == "client" else ct.OWNER),
                "この立場では実行できません")
        fields = {"chat": {"message", "addressed"}, "save": {"fields"}, "future": {"text"},
                  "upload": {"filename", "data"}, "sample": {"sample"}, "use": {"index"},
                  "review": {"outcome", "score", "note", "fit", "useful"}, "change": {"note"},
                  "reject": {"note"}, "attest": {"flags"}, "batch": {"members", "pin", "flags"}}
        required = {"op", "v"} | fields.get(op, set())
        if op == "go" and "consent" in body:
            required.add("consent")
        if op == "review" and "share" in body:
            required.add("share")
        if op not in ("new", "batch"):
            required.update(("id", "pin", "rev"))
        require(required == body.keys(), "操作項目が一致しません")
        if op == "review":
            # Acceptance consumes exactly the same validated release as a download.
            # Reconfirm the revision inside the dispatch transaction after replay.
            with self.log.transaction():
                release = self.log.get(safe_id(body["id"]))
                require(release.get("role") == "client" and accessible(release, actor, role) and release["status"] == "Delivered",
                        "検収対象の納品がありません")
                confirm(release, body)
            self.download(actor, role, release["id"], len(release["runs"]))
        with self.log.transaction():
            require(not self.closing, "終了中です")
            site = self.log.get("site")
            if op == "new":
                item = fresh(actor, role)
                if role == "owner":
                    item["facts"] = ct.summarize(self.log.items())
                self.log.append(item, actor, role, op)
                ident = item["id"]
            elif op == "batch":
                require(not site["stopped"] and actor == folio.REVIEWER, "共同審査の権限がありません")
                self._batch(actor, body)
                ident = None
            elif op in ("attest", "veto"):
                require(not site["stopped"] and actor == folio.REVIEWER, "独立審査の権限がありません")
                item = self.log.get(safe_id(body["id"]))
                decision = confirm(item, body)
                require(item.get("status") == folio.WAIT and item["check"]["installation"] == ct.installation(),
                        "有効な審査対象がありません")
                self._deadline(item)
                folio.parents(self.log, item)
                item["runs"][-1].update(reviewed_at=time(), veto=op == "veto")
                if op == "veto":
                    self._interrupt(item, "独立審査で注文全体が差し戻されました", "Blocked")
                else:
                    folio.attest(self.work, item, actor, body["flags"])
                self.log.append(item, actor, role, op, decision)
                if op == "attest":
                    self.pool.dispatch(self._work, item)
                ident = None
            elif op in ("stop", "resume"):
                require(body["id"] == "site", "停止対象が不正です")
                decision = confirm(site, body)
                self._latch(site, actor, op, decision)
                ident = None
            else:
                ident = safe_id(body["id"])
                require(ident != "site", "操作対象が不正です")
                item = self.log.get(ident)
                require(accessible(item, actor, role), "対象を参照できません")
                decision = confirm(item, body)
                require(not (busy(item) or item["status"] == folio.WAIT) or op == "cancel", "処理中です")
                require(not site["stopped"] or op in ("change", "cancel", "save", "future", "reject", "withdraw"),
                        "停止中です")
                if op in ct.BOTH | {"future", "sample", "upload"}:
                    self._draft(item, site, body)
                elif role == "client":
                    new = self._client(item, site, actor, body)
                    if new:
                        self.log.append(new, actor, role, "fork")
                        ident = new["id"]
                else:
                    self._owner(item, site, actor, body, decision)
                self.log.append(item, actor, role, op, decision if op in ct.DECISIONS else None)
                if busy(item):
                    self.pool.dispatch(self._work, item)
        return self.state(actor, role, ident)

    def _batch(self, actor, body):
        """Rebuild the two live cards and commit both decisions in the action transaction."""
        members = body["members"]
        require(type(members) is list and len(members) == 2 and
                all(type(m) is dict and type(m.get("id")) is str for m in members), "共同審査の対象が不正です")
        items, cases = [], []
        installed = ct.installation()
        for member in members:
            item = self.log.get(safe_id(member["id"]))
            require(item.get("status") == folio.WAIT and item["actor"] != actor
                    and item["check"]["installation"] == installed, "有効な審査対象がありません")
            confirm(item, member)
            self._deadline(item)
            folio.parents(self.log, item)
            cases.append((item["actor"], folio.card(self.work, item)))
            items.append(item)
        matches = joint.cards(cases)
        require(len(matches) == 1 and matches[0]["pin"] == body["pin"]
                and matches[0]["members"] == members, "共同審査の版が一致しません")
        card = matches[0]
        rows = joint.expand(card, body["flags"])
        lengths = {s["id"]: len(s["text"]) for s in card["sources"]}
        at = time()
        batch = dict(pin=card["pin"], members=[i["id"] for i in items], checks=len(card["checks"]),
                     negative=body["flags"].count(False), at=at, source_chars=sum(lengths.values()),
                     candidate_chars=sum(lengths[c["source"]] for c in card["checks"]),
                     ready=max(i["runs"][-1]["waiting_at"] for i in items))
        for item, member, flags in zip(items, members, rows, strict=True):
            decision = confirm(item, member)
            folio.attest(self.work, item, actor, flags)
            item["runs"][-1].update(batch=batch, reviewed_at=at)
            self._deadline(item)
            self.log.append(item, actor, "owner", "batch", dict(decision, batch=batch["pin"]))
        # The worker must see the committed status before doing any work.
        for item in items:
            self.pool.dispatch(self._work, item)

    def _latch(self, site, actor, op, decision):
        require(site["stopped"] == (op == "resume"), "停止状態が変わりました")
        site["stopped"] = op == "stop"
        if site["stopped"]:
            affected = [x for x in self.log.items() if busy(x) or x["status"] == folio.WAIT]
            # Notify all plants before waiting on any individual worker.
            for item in affected:
                Plant(self.work/item["path"]).request_stop()
            for item in affected:
                if item["role"] == "client" and item["runs"] and not item.get("thinking"):
                    item["runs"][-1]["stopped"] = True
                self._interrupt(item, "全体停止", "Blocked")
                self.log.append(item, "system", "core", "stopped")
        self.log.append(site, actor, "owner", op, decision)

    def _interrupt(self, item, reason, status):
        # Plant.stop latches at the Core boundary. The external offer is also barred here.
        Plant(self.work/item["path"]).stop()
        halt_job(item, reason, status)

    def _draft(self, item, site, body):
        d, op = item["draft"], body["op"]
        if op == "chat":
            msg, speaker = ct.text(body["message"], 700), body["addressed"]
            roles = ("auto", "expand", "narrow") if item["role"] == "client" else ("auto", "analyst")
            require(speaker in roles, "この相談では指名できません")
            if item["status"] in ("Draft", "Ready"):
                patch = {} if d["goal"] else {"goal": msg[:180]}
                if item["role"] == "client" and not d["request"] and len(msg) <= 500:
                    patch["request"] = msg
                ct.edit(item, patch)
                if item["role"] == "owner":
                    item["facts"] = ct.summarize(self.log.items())
            prev = item["chat"][-1]["who"] if item["chat"] else ""
            item["chat"].append(dict(who="user", text=msg))
            item.update(thinking=advice.voice(item["role"], speaker, msg, prev), path=key())
            return
        require(item["status"] in ("Draft", "Ready"), "合意済みの版は変更できません")
        if op == "save":
            ct.edit(item, body["fields"])
        elif op == "future":
            require(len(d["future"]) < 30, "保存上限です")
            d["future"].append(ct.text(body["text"]))
            ct.edit(item, {})
        elif op == "use":
            i = body["index"]
            require(type(i) is int and 0 <= i < len(item["chat"]) and
                    item["chat"][i]["who"] in advice.PROMPTS, "提案が見つかりません")
            ct.edit(item, {"note": item["chat"][i]["text"]})
        elif op in ("upload", "sample"):
            if op == "sample":
                sample = (core.examples() | folio.examples(core.EXAMPLES)).get(ct.text(body["sample"], 40))
                require(sample, "資料が見つかりません")
                name, data = sample["filename"], sample["data"]
                d.update(request=sample["request"], goal=d["goal"] or sample["name"])
            else:
                name = ct.text(body["filename"], 120)
                require("/" not in name and "\\" not in name and "\n" not in name and
                        type(body["data"]) is str, "ファイル名が不正です")
                try:
                    data = base64.b64decode(body["data"], validate=True)
                except ValueError:
                    raise Halt("添付を読み取れません") from None
                require(0 < len(data) <= 2_000_000, "添付は2 MB以内です")
            d["attachment"] = dict(name=name, sha256=self.log.put(data), size=len(data))
            ct.edit(item, {})
        elif op == "check":
            if item["role"] == "owner":
                item["facts"] = ct.summarize(self.log.items())
            try:
                spec = ct.assess(item, self.log, site)
            except Halt as exc:
                item.update(check=None, status="Draft", reason=str(exc))
            else:
                item.update(check=spec, status="Ready", reason="")

    def _freeze(self, item, site, actor):
        require(item["status"] == "Ready" and version(ct.assess(item, self.log, site)) == version(item["check"]),
                "最新の条件を再確認してください")
        item["contract"] = ct.freeze(item, site, actor)

    def _enqueue(self, item):
        item.update(status="Queued", path=key(), reason="")
        budget = time()+item["draft"]["seconds"]
        until = min(budget, ct.deadline(item["draft"]["deadline"]) or budget)
        item["runs"].append(dict(root=item["path"], contract=version(item["contract"]), until=until,
                                 attempt=len(item["runs"])+1))

    def _client(self, item, site, actor, body):
        op = body["op"]
        if op == "go":
            self._freeze(item, site, actor)
            if folio.is_folio(item):
                require(body.get("consent") is True, "独立審査への同意が必要です")
                item["contract"]["consent"] = True
            else:
                require("consent" not in body, "対象外の操作です")
            self._enqueue(item)
            if folio.is_folio(item):
                # Later grants cannot alter a contract already in the queue.
                item["runs"][-1]["eligible"] = [p["id"] for p in folio.parents(self.log, item)]
        elif op == "withdraw":
            require(item["status"] == "Accepted" and item.get("share") is True, "撤回できる許可がありません")
            item.update(share=False, withdrawn=True)
            for child in self.log.items():
                if not child["runs"] or item["id"] not in child["runs"][-1].get("parents", {}):
                    continue
                if child["status"] in (folio.WAIT, "Queued", "Running"):
                    self._interrupt(child, "原文の利用許可が撤回されました", "Blocked")
                elif child["status"] in ("Delivered", "Accepted", "Conditional", "Changed"):
                    if child.get("thinking"):
                        self._interrupt(child, "利用許可の撤回により中断しました", "Blocked")
                    child.update(invalidated=True, reason="元の引用の利用許可が撤回されたため、再取得・検収はできません。")
                else:
                    continue
                self.log.append(child, "system", "core", "withdraw-dependent")
        elif op == "cancel":
            require(item["status"] in ("Queued", "Running", "Checking", folio.WAIT), "中止できる注文ではありません")
            self._interrupt(item, "発注者がこの注文を中止しました", "Cancelled")
        elif op in ("change", "review"):
            if op == "review":
                qualification.confirm(item["contract"])
                result = ct.feedback(item, actor, body)
                if folio.is_folio(item):
                    folio.parents(self.log, item)
                    require(type(body.get("share")) is bool, "再利用の意思を確認してください")
                    if body["share"]:
                        require(item["shareable"] and result["outcome"] == "accept" and result["fit"]
                                and result["useful"], "再利用できない版です")
                    result["share"] = item["share"] = body["share"]
                else:
                    require("share" not in body, "対象外の操作です")
                item["feedback"].append(result)
                outcome = result["outcome"]
                if outcome == "defect":
                    self._enqueue(item)
                    if folio.is_folio(item):
                        # A disputed delivery cannot re-certify itself from the same evidence.
                        item["runs"][-1]["eligible"] = []
                    return
                item["status"] = {"accept": "Accepted", "conditional": "Conditional",
                                  "change": "Changed"}[outcome]
                if outcome != "change":
                    return
            require("contract" in item, "変更元がありません")
            new = fresh(actor, "client")
            new.update(parent=dict(id=item["id"], contract=version(item["contract"])),
                       draft=deepcopy(item["draft"]))
            new["draft"]["open"] = ct.text(body["note"])
            item.setdefault("changes", []).append(new["id"])
            return new

    def _owner(self, item, site, actor, body, decision):
        op, state = body["op"], item["status"]
        if op == "experiment":
            self._freeze(item, site, actor)
            item.update(status="Experiment", path=key(), experiment=None)
            item["lab"] = item["path"]
        elif op == "reject":
            require(state in ("Reviewed", "Adopted"), "採否対象がありません")
            item.update(status="Rejected", reason=ct.text(body["note"]))
        elif op in ("adopt", "apply"):
            require(state == ("Reviewed" if op == "adopt" else "Adopted") and
                    site["active"] is None and site["generation"] == item["check"]["generation"]
                    and ct.installation() == item["check"]["installation"], "採否条件または設置版が不一致です")
            proof = improve.verify(self.work/item["lab"], item["contract"]["draft"]["trial"])
            require(proof["eligible"] and proof == item["experiment"], "採用条件を満たしません")
            if op == "adopt":
                item.update(status="Adopted", reason="")
            else:
                item.update(status="Active", previous=site["strategy"], generation=site["generation"]+1)
                site.update(strategy=item["draft"]["trial"]["candidate"], active=item["id"],
                            generation=item["generation"])
                self.log.append(site, actor, "owner", op, dict(decision, change=item["id"]))
        elif op in ("measure", "rollback"):
            require(state in ("Active", "Measured") and site["active"] == item["id"]
                    and site["generation"] == item["generation"], "稼働版が不一致です")
            if op == "rollback":
                site.update(strategy=item["previous"], active=None, generation=site["generation"]+1)
                self.log.append(site, actor, "owner", op, dict(decision, change=item["id"]))
            item.update(status="Measuring" if op == "measure" else "Restoring", path=key(),
                        measuring=dict(strategy=site["strategy"], generation=site["generation"]))

    def _work(self, ident, path, lane):
        """Only a committed action can dispatch. No long inference under the journal mutex."""
        try:
            with self.log.transaction():
                item = self.log.get(ident)
                if item.get("path") != path or self.log.get("site")["stopped"]:
                    return
                if item["status"] == folio.WAIT:
                    return
                require(self.pool.lane(item) == lane, "実行条件が変更されました")
                if item["status"] == "Queued":
                    item["runs"][-1]["lane"] = lane
                    item.update(status="Running")
                    self.log.append(item, "worker", "core", "start")
            room = self.work/path
            status = item["status"]
            if item.get("thinking"):
                speaker = item["thinking"]
                data = advice.context(item)
                try:
                    reply = advice.advise(room, speaker, data)
                except Exception:
                    reply = advice.guide(speaker, data)
                    reply.update(source="助言設備が応答せず、規則で案内")
                if speaker == "analyst":
                    facts = item["facts"]
                    reply.update(observed=facts["source"], text=(
                        f'観測　納品{facts["delivered"]}/{facts["trials"]}件、手直し{facts["rework"]}回、'
                        f'設備呼出{facts["calls"]}回。検収{facts["reviews"]}件。\n仮説・提案　'+reply["text"][:380]))
                item["chat"].append(dict(who=speaker, **reply))
                del item["thinking"]
                action = "advice"
            elif status == "Running":
                action = self._production(item, room)
            elif status == "Experiment":
                result = improve.experiment(room, item["contract"]["draft"]["trial"])
                item.update(status="Reviewed" if result["eligible"] else "Rejected", experiment=result,
                            reason=result["reason"])
                action = "experiment-result"
            else:
                require(status in ("Measuring", "Restoring"), "測定状態が不正です")
                result = improve.measure(room, item["measuring"]["strategy"])
                source = item["experiment"]["before" if status == "Restoring" else "after"]
                equal = all(result[k] == source[k] for k in ("strategy", "status", "sha256", "calls", "rework"))
                item.setdefault("effects", []).append(dict(**result, job=path, generation=item["measuring"]["generation"],
                                                          matched=equal))
                item.update(status="Measured" if status == "Measuring" else "RolledBack",
                            reason="" if equal else "実測が想定と一致しません。運転を確認してください。")
                action = "measured"
            with self.log.transaction():
                active = self.log.get(ident)
                if active.get("path") != path or self.log.get("site")["stopped"]:
                    return
                if action != "advice":
                    require(active["check"]["installation"] == ct.installation(), "運転中の版変更")
                    Plant(room).check()
                if item["role"] == "client" and action in ("production", "prepared"):
                    self._deadline(item)
                    qualification.confirm(item["contract"])
                    if folio.is_folio(item):
                        folio.parents(self.log, item)
                if action != "prepared":
                    del item["path"]
                self.log.append(item, "worker", "core", action)
        except Exception as exc:
            with self.log.transaction():
                live = self.log.get(ident)
                if live.get("path") == path:
                    exhausted = isinstance(exc, Halt) and exc.status == "Exhausted"
                    halt_job(live, "予算または期限を超えました" if exhausted else
                             "運転または照合が成立しなかったため、提供を遮断しました。",
                             "Exhausted" if exhausted else "Blocked")
                    self.log.append(live, "worker", "core", "interlock")

    @staticmethod
    def _deadline(item):
        run = item["runs"][-1]
        if time() >= run["until"]:
            raise Halt("deadline", "Exhausted")

    def _production(self, item, room):
        d = item["contract"]["draft"]
        run = item["runs"][-1]
        require(run["contract"] == version(item["contract"]) and ct.installation() == item["check"]["installation"],
                "注文契約と設置版の不一致")
        self._deadline(item)
        start = monotonic_ns()
        args = (room, d["request"], d["attachment"]["name"], self.log.load(d["attachment"]["sha256"]),
                item["contract"]["deployment"]["strategy"])
        timer = Timer(max(0, run["until"]-time()), Plant(room).stop)
        timer.start()
        try:
            if folio.is_folio(item):
                with self.log.transaction():
                    selected = folio.parents(self.log, item)
                return folio.produce(room, args[3], item, selected)
            if "authority" in item["contract"]["requirements"]:
                args += (item["contract"]["requirements"]["authority"],)
            result = core.produce(*args)
            self._deadline(item)
            with self.log.transaction():
                require(self.log.get(item["id"]).get("path") == room.name, "中止")
                item["status"] = "Checking"
                self.log.append(item, "worker", "core", "inspect")
            require(result == core.verify(*args), "受入不一致")
            self._deadline(item)
        finally:
            timer.cancel()
            timer.join()
        if result["status"] == "Delivered":
            require(result["g1"] and result["sha256"] and result["manifest"], "未確定の成果物")
        run.update(result=dict(result, wall_ns=monotonic_ns()-start),
                   binding=version(dict(contract=run["contract"], g1=result["g1"], manifest=result["manifest"])))
        item.update(status=result["status"], reason=result["reason"])
        return "production"

    def download(self, actor, role, ident, revision):
        require(role == "client" and type(revision) is int, "取得権限がありません")
        with self.log.transaction():
            item = self.log.get(ident)
            require(item.get("role") == "client" and item["actor"] == actor and
                    item["status"] in ("Delivered", "Accepted", "Conditional", "Changed")
                    and len(item["runs"]) == revision and not self.log.get("site")["stopped"],
                    "この納品版は取得できません")
            run = item["runs"][-1]
            result = run["result"]
            contract = item["contract"]
            require(result["status"] == "Delivered" and run["contract"] == version(contract)
                    and contract["requirements"]["installation"] == ct.installation()
                    and run["binding"] == version(dict(contract=run["contract"], g1=result["g1"],
                                                        manifest=result["manifest"])), "納品版の不一致")
            d = contract["draft"]
            args = (self.work/run["root"], d["request"], d["attachment"]["name"],
                    self.log.load(d["attachment"]["sha256"]), contract["deployment"]["strategy"])
            if "authority" in contract["requirements"]:
                args += (contract["requirements"]["authority"],)
            selected = folio.parents(self.log, item) if folio.is_folio(item) else None
        # Replay the actual Core inspection without blocking a concurrent STOP.
        blob = (core.delivery(*args) if selected is None else
                folio.delivery(self.work, args[3], item, selected))
        with self.log.transaction():
            qualification.confirm(contract)
            if selected is not None:
                folio.parents(self.log, item)
            require(self.log.get(ident) == item and not self.log.get("site")["stopped"]
                    and digest(blob) == result["sha256"] and digest((args[0]/"runs/job/manifest.json").read_bytes())
                    == result["manifest"], "納品物が変更されました")
        return result["filename"], blob
