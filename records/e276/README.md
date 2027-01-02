# E276　初回の不適合と3種類の後続制作

[実測と判断](../../docs/e276.md) ／ [事前条件と封印後診断の区分](../../docs/e276-protocol.md) ／ [既存35開始](../../docs/e276-signals.md)

* 基準 cpe-e275-v1。運転版 21f40b4a、[既知3注文](../../examples/e276)の比較先、初期観測の[照合](signals.json)。各注文で元の担当先行の最初の2枠と同じ発注・応答だけを再生した。主対照は元の注文の baseretunea にある。旧記録の後続は移送しない。
* [対象外の発注と保持の再演](guard.json)と経路の照合 c9844606。[分岐の再構成](comparison.json)の state は各注文の予約（[E267](e267.json)、[E269](e269.json)、[E275](e275.json)）と一致する。予約の wall_ns は時間上限から控除した旧運転全体の生産時間であり、先行2枠の実測時間ではない。
* 各注文の basejointdutya は対発注、basewholedutya は全体発注の試行。ZIP内には比較用の先行2枠が再録されている。[費用](cost.json)では prefix は歴史的先行、tail は継続、cold は先行の再検査。各 total は単独相当、standalone_sum は各経路の単独相当の総和、including_old は過去の実費を一度足した比較費、actual は今回の追加実費。wall_ns は各実行の時間。実行中のサーバーCPUを途中値から推定せず、終了後の集計だけを使う。
* 公開観測と生産結果を封印した後、各注文の当時の受入条件で[独立再検査](cost-score.json)。null は未測。[既存の成立集合との比較](delta-score.json)は 0d9f515a で指定した事後診断。公開検査未完の実物に独立試験をかけない。過去の正解、試験入力、後続応答を発注に使わない。既知の結果を新規納品に含めない。
* [Python 3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e275-v1。公開再検証では以下を用い、モデルを呼ばない。

```sh
python3 -B verify_modeling.py e276
git diff --exit-code 21f40b4a cpe-e276-v1 -- cpe tests study_fork274.py study_start276.py examples/e276
```
