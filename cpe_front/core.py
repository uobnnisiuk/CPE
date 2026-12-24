"""E31 installation adapter. Core owns admissibility, QA and release decisions.

One fresh Plant per submitted production or shadow job. File names from the
client are never interpreted as host paths. Callers keep the returned manifest
and delivery digest in the separate authorization record.
"""
import csv
import os
from pathlib import Path
import subprocess
import sys
import zipfile
import zlib

from cpe import line
from . import qualification
from cpe.generative import dispatch, planning, runtime as generate, verify as software
from cpe.generative.llama import Local
from cpe.orders import devices, intake, runtime as sheets
from cpe.orders.catalog import FAMILIES
from cpe.plant import SECONDS, Halt, Plant, audit, decode, digest, read, require, save_new

EXAMPLES = Path(__file__).resolve().parents[1]/"examples"
LOTS = ("ops", "pilot", "next", "version")
TICKETS = "開発票を分類し、担当別の作業票を作成してください。"
FAULTS = (OSError, LookupError, TypeError, ValueError, OverflowError, RecursionError,
          subprocess.SubprocessError, csv.Error, zipfile.BadZipFile, zlib.error)
PROFILES = {
    "group_sum": ("合計表", "指定列でグループ化し、金額や件数の合計を照合します。", "CSV", "分類列と非負整数の集計列"),
    "metrics": ("複合集計", "件数、種類数、合計、最大・最小などを照合します。", "CSV", "分類2列、指標8件まで"),
    "maintenance": ("設備保全", "停止記録から日報・集計・作業票を作成し照合します。", "ZIP", "仕様書と設備・停止記録の2表"),
    "comparison": ("計画実績の照合", "計画と実績の差異・片側欠落を照合します。", "ZIP", "plan.csv と actual.csv"),
    "selection": ("制約下の選定", "限度内で評価合計を最大化する候補を選び、最適性を検査します。", "CSV", "候補・消費・評価と上限値"),
    "investigation": ("調査対象の選定", "計画実績の照合と、調査対象の選定を一括で検査します。", "ZIP", "計画・実績・工数の3表"),
}


def _available():
    return all(os.environ.get(key) and Path(os.environ[key]).is_file() for key in ("E9_Q40", "E4_SERVER"))


def _kind(profile):
    return "group" if profile == "group_sum" else profile


def catalog():
    rows = [dict(kind="tickets", title="開発票の分類", description=TICKETS, formats=["JSON"],
                 limits=["設置側で独立検査用の照合表を登録済みのロット"], blocked=["照合表のない資料"])]
    for key, (title, description, fmt, limit) in PROFILES.items():
        if key in FAMILIES:
            rows.append(dict(kind=_kind(key), title=title, description=description, formats=[fmt],
                             limits=[limit, "表は1,000行まで"], blocked=["列・要求の不一致、未対応の条件"]))
    rows.append(dict(kind="software", title="小規模ソフトウェア", formats=["JSON"],
                     description="関数仕様と公開例からPythonモジュールを作成します。",
                     limits=["外部仕様1件または関数3件まで", "隔離した実行環境で検査",
                             "追加検査を必須にするときは承認済み資料を .verified.json 名で添付",
                             "全項目を承認資産から作れる場合はモデル不要"],
                     blocked=["公開検査例の不足", "推論が必要で設備が未設定"] if not _available() else ["公開検査例の不足"]))
    return rows


def examples():
    def sample(label, path, request):
        return dict(name=label, request=request, filename=path.name, data=read(path))

    result = {key: sample("開発票 · "+key, EXAMPLES/(key+".json"), TICKETS) for key in LOTS[:2]}
    result["expense"] = sample("部門別の金額集計", EXAMPLES/"expense.csv", "部門別に金額の合計をCSVで作成してください。")
    for key, era, file in (("metrics", 12, "orchard.csv"), ("comparison", 15, "press.zip"),
                           ("selection", 17, "museum.csv"), ("investigation", 18, "flora.zip")):
        path = EXAMPLES/f"e{era}"/file
        request = decode(read(path.parent/"orders.json"))[path.stem]
        result[key] = sample(PROFILES[key][0], path, request)
    path = EXAMPLES/"e9/final/east.json"
    result["software"] = sample("配送物の集計プログラム", path, decode(read(path))["request"])
    return result


def _gold(data):
    # Exact installed input bytes; the upload cannot supply a grading file.
    for key in LOTS:
        if data == read(EXAMPLES/(key+".json")):
            return EXAMPLES/(key+".gold.json")
    raise Halt("照合表のある開発票ロットを添付してください。")


def _check(request, filename, data, *, live):
    require(type(request) is str and 0 < len(request) <= 500 and request.strip() == request,
            "依頼文を500文字以内で入力してください。")
    require(type(data) is bytes and 0 < len(data) <= 2_000_000, "2 MB以内の資料が必要です。")
    require(type(filename) is str and 1 <= len(filename) <= 120 and filename.isprintable()
            and "/" not in filename and "\\" not in filename, "ファイル名を確認してください。")
    suffix = filename.rpartition(".")[2].lower()
    require(suffix in ("csv", "zip", "json"), "CSV・ZIP・JSONのいずれかを指定してください。")
    if suffix == "json":
        require(len(data) <= 200_000, "JSONは200 KB以内で指定してください。")
        obj = decode(data)
        mandatory = filename.lower().endswith(".verified.json")
        require(not mandatory or (type(obj) is dict and "interface" in obj
                and not {"tickets", "sections"} & obj.keys()), qualification.EXPIRED)
        if type(obj) is dict and "tickets" in obj:
            require(request == TICKETS, "登録済みの依頼文を指定してください。「"+TICKETS+"」")
            line.validate(obj)
            read(_gold(data))
            return dict(kind="tickets", profile="tickets", products=["delivery.json"], seconds=SECONDS,
                        criteria=["全票を1回ずつ正しい担当へ配分", "所要時間と並び順を独立照合"])
        if type(obj) is dict and "sections" in obj:
            from cpe.evidence.documents import validate
            spec = validate(obj)
            require("pairs" not in obj and request == obj["request"], "依頼文と設問別引用の仕様を確認してください。")
            require(not live or _available(), "引用の設備が未設定です。")
            return dict(kind="folio", profile="folio", products=spec["products"], seconds=100,
                        criteria=["全問に別々の原文を引用し、出典と一致",
                                  "管理者が期限内に独立審査、別工程で原文と承認を照合"])
        specs = planning.intake(obj, request)
        authority = qualification.resolve(data, mandatory, live)
        if authority:
            return dict(kind="software", profile="software", products=["solution.py"],
                        seconds=generate.LIMITS["seconds"], authority=authority,
                        criteria=["関数の宣言・依存・操作制限を検査", "公開5例と設置側の追加12例を全件照合",
                                  "生成設備を使用" if authority["requires_model"] else "承認済み資産で全項目を合成"])
        if live:
            require(_available(), "生成用の設備が未設定です。設置者にご確認ください。")
        examples_count = sum(len(item["tests"]) for item in specs.values())
        return dict(kind="software", profile="software", products=["solution.py"],
                    seconds=generate.LIMITS["seconds"],
                    criteria=["関数の宣言・依存・操作制限を検査", f"公開検査例{examples_count}件を隔離環境で照合"])
    files = intake.unpack(data, filename)
    for name, text in files.items():
        if name.lower().endswith(".csv"):
            devices.load_table(text)
    contract = intake.resolve(request, files)
    profile = contract["kind"]
    FAMILIES[profile].acceptance(contract)
    return dict(kind=_kind(profile), profile=profile, products=contract["products"], seconds=SECONDS,
                criteria=[PROFILES[profile][1], "出力一式を元資料から再検査し、独立した条件検査にも合格"])


def check(request, filename, data):
    try:
        return _check(request, filename, data, live=True)
    except (Halt, *FAULTS) as exc:
        if isinstance(exc, Halt) and str(exc).endswith(("。", "」")):
            raise
        raise Halt("依頼文、資料の形式・列、公開検査例が登録条件に合いません。") from None


def _source(root, filename):
    return root/("input."+filename.rpartition(".")[2].lower())


def _produce(root, request, filename, data, strategy, authority=None):
    contract = check(request, filename, data)
    require(contract["kind"] != "folio", "独立審査が必要です。")
    plant = Plant(root)
    plant.check()
    path = _source(root, filename)
    require(strategy in ("title-first", "coverage"), "未承認の構成です。")
    require(contract.get("authority") == authority, qualification.EXPIRED)
    if authority:
        checks = qualification.approved(data, authority)
        dispatch.produce(root, data, checks, authority["assurance"], "adaptive")
        return verify(root, request, filename, data, strategy, authority)
    save_new(path, data)
    if contract["kind"] == "tickets":
        line.run(plant, "job", path, _gold(data), line.Recipe(strategy=strategy))
    elif contract["kind"] == "software":
        with Local("q40") as model:
            generate.submit(plant, "job", request, path, model, expected_attachment=digest(data))
    else:
        sheets.submit(plant, "job", request, path)
    return verify(root, request, filename, data, strategy, authority)


def produce(root, request, filename, data, strategy="title-first", authority=None):
    try:
        return _produce(root, request, filename, data, strategy, authority)
    except (Halt, *FAULTS):
        raise Halt("注文を完了できませんでした。設備・停止状態・入力の版を確認してください。") from None


def _tickets(path, source, gold, strategy, hashes, stats):
    # Core E1's standalone verifier reconstructs the queues, validates G1-G3,
    # all resource and authority transitions, inspection and release.
    check = subprocess.run([sys.executable, "-I", "-B", EXAMPLES.parent/"verify.py", path, source, gold],
                           capture_output=True, check=True, timeout=15, env={})
    result = decode(check.stdout)
    require(result["run"] == "job" and result["calls"] == stats["calls"]
            and result["delivery_sha256"] == hashes["delivery.json"]
            and decode(read(path/"g2.json"))["recipe"] == line.Recipe(strategy=strategy).config(),
            "unbound ticket order")


def _verified(root, request, filename, data, strategy, authority=None):
    plant = Plant(root)
    plant.check()
    contract = _check(request, filename, data, live=False)
    require(contract.get("authority") == authority, qualification.EXPIRED)
    receipt = dispatch.verify(root, data, authority["assurance"], "adaptive") if authority else None
    kind = contract["kind"]
    src = _source(root, filename)
    require(read(src) == data, "changed attachment")
    path = plant.lookup("job")
    manifest = audit(path)
    stats = decode(read(path/"summary.json"))
    status = stats["status"]
    require(status in ("Blocked", "Exhausted", "Delivered"), "unknown state")
    result = dict(kind=kind, status=status, calls=stats["calls"], rework=stats.get("rework", stats.get("repairs", 0)),
                  elapsed_ns=stats.get("elapsed_ns", stats.get("inference_ns", 0)+stats.get("test_ns", 0)),
                  input_tokens=stats.get("input_tokens", 0), output_tokens=stats.get("output_tokens", 0),
                  tools=stats.get("tools", 0), manifest=digest(read(path/"manifest.json")),
                  g1=manifest.get("g1.json"), sha256=None, filename=None, reason="")
    if status != "Delivered":
        result["reason"] = ("試行または資源の上限に達しました。" if status == "Exhausted"
                            else "工程または検査が成立しませんでした。資料と条件を再確認してください。")
        return result, None
    if kind == "tickets":
        _tickets(path, src, _gold(data), strategy, manifest, stats)
        output = "delivery.json"
    else:
        package = software.verify if kind == "software" else sheets.verify
        checked = receipt if authority else package(path, src, request)
        output = "delivery.zip"
        require(checked["status"] == "Verified" and checked["package"] == manifest[output], "invalid package")
    blob = read(path/output)
    require(read(src) == data and digest(blob) == manifest[output] and manifest == audit(path)
            and result["manifest"] == digest(read(path/"manifest.json")), "verification drift")
    plant.check()
    result.update(sha256=digest(blob), filename=output)
    return result, blob


def _replay(root, request, filename, data, strategy, authority=None):
    try:
        return _verified(root, request, filename, data, strategy, authority)
    except (Halt, *FAULTS):
        raise Halt("元資料、検査、出荷許可の照合が完了しませんでした。") from None


def verify(root, request, filename, data, strategy="title-first", authority=None):
    return _replay(root, request, filename, data, strategy, authority)[0]


def delivery(root, request, filename, data, strategy="title-first", authority=None):
    _, blob = _replay(root, request, filename, data, strategy, authority)
    require(blob is not None, "検査済みの納品物がありません。")
    return blob
