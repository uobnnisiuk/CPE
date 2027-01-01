# E259　担当単作の継続、接続、組立の記録

[事前条件](../../docs/e259-protocol.md) ／ [実測・採否](../../docs/e259.md) ／ [発注順](../../examples/e259/manifest.json)

* c4b799c で生産コード、eca8dde で注文と条件、6b09737 で測定を固定。aは開始71、bは83。別担当が作成と独立審査を分担し、制御担当は全28運転後に開封した。
* 3b30ab2 で[校正](calibration.json)、[運転](campaign.json)、[正式受入](results.json)、[各版と費用](production.json)、[独立照合](production-score.json)、[得失](movement.json)、[再判断と発注の照合](decisions.json)、[担当](duties.json)と[担当の照合](duties-score.json)、[改変拒否と復旧](challenges.json)を固定。各ZIPに実物と発注、応答、採否、観測の来歴。null は独立成立数などが未観測。独立QA入力・別担当の照合記録は隔離保管。
* 当番表の納品本文は[既設の担当先行](products/baseretuneb/q2/runs/dispatch/library.py.txt)と[再判断あり](products/baselinkworkb/q2/runs/dispatch/library.py.txt)で同一。背景図の正式納品なし。
* 39dbe60 で[事後比較](../../docs/e259-contrast.md)を指定。eaf8c89 で[4追加推論](contrast.json)を固定後に[独立集計](contrast-score.json)。4168c6a で[当番表の小検査](balance.json)を固定後に[入力を合わせた照合](balance-score.json)。正式受入には使わない。
* 生産実装と試験が同じE258と共通の[3.12](python312.txt) ／ [3.14](python314.txt)。公開確認は以下。切戻しは別作業先で cpe-e258-v1。今回の実験制御を含まない版は cpe-e257-v1。

```sh
python3 -B verify_modeling.py e259
git diff --exit-code eca8dde cpe-e259-v1 -- cpe tests examples/e259 docs/e259-protocol.md bench_studio.py studio_evidence.py exam_studio.py
```
