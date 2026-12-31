# E228　運転と検算

[事前固定](../../docs/e228-protocol.md) ／ [追加診断の範囲](../../docs/e228-splice.md) ／ [分析と採否](../../docs/e228.md)

* [公開注文](../../examples/e228/q1.json)、[校正](calibration.json)、[運転順](campaign.json)、[封印後の判定](results.json)。a は開始71、b は開始83。各ZIPに発注、推論と設備操作、G3の稿と保持、停止の履歴を含む。出荷物なし。
* [活動と資源](capacity.json)、[各稿と保持の独立成績](movement.json)、[枠ごとの対照](choices.json)、[先行稿の和集合に対する独立集計](choices-score.json)。[交付した内容と対象](transport.json)、[当初計画した部分移植](transfer.json)・[独立集計](transfer-score.json)、[各運転の改変検出と復旧](challenges.json)。同じ対象で相補的な得失がなく、移植は対象外。
* [事後の関数移植](splice.json)・[独立集計](splice-score.json)、[同時移植](joint.json)・[独立集計](joint-score.json)。保持も納品も変更しない。単独の候補はまず全件を計算して固定し、同時移植はその公開記録を照合して再構成する。候補ごとに公開検査と独立集計を分離している。
* 注文と生産条件は9c0d219で固定。[Python 3.12.3](python312.txt)・[3.14.11](python314.txt) 各1,137件はE227と生産・試験ソースが同じ6fe5e56の結果を共用。追加の分析はタグから別途検算する。

全タグのある Linux x86-64、Python 3.12、libseccomp 環境で公開記録を検算できる。

```sh
python3 -B verify_modeling.py e228
git diff --exit-code 9c0d219 cpe-e228-v1 -- cpe tests examples/e228 bench_studio.py studio_evidence.py exam_studio.py docs/e228-protocol.md
git diff --exit-code cpe-e227-v1 cpe-e228-v1 -- cpe tests
```

独立検査を保有する場合は `python3 -B verify_modeling.py e228 "$EXAMS"`。全系列は `./verify_e228_series.sh`。新規の実運転は既設の E4_SERVER と E9_Q40 を指定し、`python3 -B bench_studio.py examples/e228 "$NEW"` を未使用の出力先で実行する。切戻しは cpe-e227-v1、研究開始時点は cpe-e226-v1 を元の記録とともに別展開する。
