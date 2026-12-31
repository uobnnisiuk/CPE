# E236　操業での転移と封印後の利用条件

[固定条件](../../docs/e236-protocol.md) ／ [実績・費用・採否](../../docs/e236.md) ／ [履歴比較の範囲](../../docs/e236-pairs.md) ／ [追加発注と支援](../../docs/e236-followup.md)

* [スキャナー](../../examples/e236/q1.json)、[入館記録](../../examples/e236/q2.json)、[校正](calibration.json)、[運転順](campaign.json)、[独立受入](results.json)、[正式発行](products)。a は71、b は83。ZIPに実際の発注・応答、G3の試行、依存関係、設備操作、保持判断を保存。[運転ごとの比較](production.json)は opportunities と interventions を分けた。[独立条件の得失](movement.json)、[先行稿との比較](production-score.json)、[改変検出と復旧](challenges.json)。未測定は null。
* [履歴を交差](pairs.json)と[別採点](pairs-score.json)。キーは利用先 from 供給側。既知の[発注変更の照合](switch.json)と[別採点](switch-score.json)。9c8e066で公開側を固定。matched が偽の開始には応答を割り当てなかった。
* [過去稿の位置別再観測](positions.json)。[事後支援9案](receiver.json)と[構成品](diagnostic-only)、[公開条件から全幅を再確認](sampling.json)。[追加7発注の実推論](history.json)はスキャナー6件と、既知のはかりの独立制作1件。[両診断の独立集計](followup-score.json)は公開結果を各々固定した後に計算。すべて正式発行対象外。
* 569b635の実生産、8c2ed5dの成績固定。回帰は同じソースと試験のE235と共通で[3.12.3](python312.txt)と[3.14.11](python314.txt)各1,188件。全タグ、Linux x86-64、既設の隔離設備を使う。

```sh
python3 -B verify_modeling.py e236
git diff --exit-code cpe-e235-v1 cpe-e236-v1 -- cpe tests
git diff --exit-code 569b635 cpe-e236-v1 -- cpe tests examples/e236 docs/e236-protocol.md bench_studio.py studio_evidence.py exam_studio.py
git diff --exit-code 9c8e066 cpe-e236-v1 -- study_pairs236.py study_switch236.py records/e236/pairs.json records/e236/switch.json
git diff --exit-code a696d12 cpe-e236-v1 -- study_receiver236.py records/e236/receiver.json
git diff --exit-code 71d59a4 cpe-e236-v1 -- cross_history236.py records/e236/history.json
```

非公開資料の保有環境では `python3 -B verify_modeling.py e236 "$EXAMS"`。全系列は `./verify_e236_series.sh`。新たな実推論には569b635を別展開して既設の E4_SERVER と E9_Q40 を指定し、`python3 -B bench_studio.py examples/e236 "$NEW"` を未使用の出力先に実行する。追加診断の再発注は別展開の固定版で `python3 -B cross_history236.py run "$OTHER"`。比較の切戻しは cpe-e235-v1、研究開始時点は cpe-e234-v1 を別展開する。
