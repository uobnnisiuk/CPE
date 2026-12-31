# E230　未使用の注文と検算

[事前固定](../../docs/e230-protocol.md) ／ [分析と採否](../../docs/e230.md) ／ [既知診断](../e229/README.md)

* [公開注文](../../examples/e230/q1.json)、[校正](calibration.json)、[運転順](campaign.json)、[封印後の判定](results.json)。a は開始71、b は開始83。各ZIPに発注、推論と設備操作、G3の稿と保持、停止の履歴を含む。
* [制作と資源](capacity.json)、[各稿と保持の独立成績](movement.json)、[発注と移植](choices.json)、[全先行稿との独立比較](choices-score.json)、[改変検出と復旧](challenges.json)。transfer の proposals は独立再試行ごとの移植の可否と保持、follow_up は統合後に未達を示して次の発注を変更した記録。pairs は同じseedで依頼・応答・保持の一致を調べる。
* observed_union は全案が一度でも満たした条件数。confirmed_new はその提案より前にどの案も満たさず、未観測もなかった条件のうち新たに満たした数。selected は提案後に保持した稿番号。未観測を含む場合、単独最高と和集合は観測できた範囲で扱う。
* 事前条件と操業は71a8596で固定。[Python 3.12.3](python312.txt)・[3.14.11](python314.txt) 各1,150件はE229と生産・試験ソースが同じ8e630f6の結果を共用。追加の分析はタグから別途検算する。

全タグのある Linux x86-64、Python 3.12、libseccomp 環境で公開記録を検算できる。

```sh
python3 -B verify_modeling.py e230
git diff --exit-code 71a8596 cpe-e230-v1 -- cpe tests examples/e230 bench_studio.py studio_evidence.py exam_studio.py docs/e230-protocol.md
git diff --exit-code cpe-e229-v1 cpe-e230-v1 -- cpe tests
```

独立検査を保有する場合は `python3 -B verify_modeling.py e230 "$EXAMS"`。全系列は `./verify_e230_series.sh`。新規の実運転は既設の E4_SERVER と E9_Q40 を指定し、`python3 -B bench_studio.py examples/e230 "$NEW"` を未使用の出力先で実行する。切戻しは cpe-e229-v1、研究開始時点は cpe-e228-v1 を元の記録とともに別展開する。

### 操業を終えた後の調査

[分離と継続の条件](../../docs/e230-recovery.md)は結果を順に見て決めた。独立全体再試行の全稿を使い、同じ制作物の4方式分を重ねて数えない。

* [各組をもう一度検査した公開結果](recovery.json)・[独立集計](recovery-score.json)。first は前の組、last は後の組、both は両方を出現順で検査したもの。どの方法でも出荷はしない。
* [一関数ずつ制作を続行した判断と現物](continuation.json)・[独立集計](continuation-score.json)。操作の固定は8791e87。plain はG1、history は同じ発注に前半3本で共通した公開失敗の実測も添えた。new_over_prefix は最初の前半3本の和にない成立、new_over_all は元の5稿を分離した全10案の和にもない成立。gained と lost は変更前の保持に対する増減。
* 続行の再取得は同じ設備で `python3 -B cross_recovery230.py run "$OTHER"` を別の未使用の出力先で実行する。通常の操業と混ぜない。検算は上記の入口に含まれる。

### 追加の実測

事後診断の71の第5枠について、片面資料だけ、両面資料だけ、両方の順に原要求から小例を構成した。独立採点の入力や判定を利用せず、既存の隔離設備で比較する。操業にも採点にも戻さない。

```sh
python3 -B - <<'PY'
from cpe.studio import linked_worker
from pathlib import Path
from cpe.plant import decode, read
from study_outcome import receipts
from study_recovery230 import split
root = Path("records/e230")
order, book, _ = receipts(root, "basealonea", "q1")
checks = decode(read(root/"continuation.json"))
before = next(split(order, book["attempts"][2]))[1]
spec = dict(names=[a["name"] for a in order["api"]], probes=[[-1], [1], [2], [2,-1]])
for label, text in [("before", before)] + [
    (k, checks[k]["call"]["product"]) for k in ("a-plain-5", "a-history-5")
]:
    print(label, [v["blank_backs"] for v in linked_worker.sample(text, spec)])
PY
```

|第5枠|片面1ページ|両面1ページ|両面2ページ|両面2ページの後に片面1ページ|
|---|---|---|---|---|
|変更前|[]|[]|[]|[]|
|G1のみ|[2]|[]|[]|[6]|
|実測併記|[]|[]|[2]|[2]|
