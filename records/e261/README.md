# E261　原文から選んだ必要条件、変更された活動と受入

[事前条件](../../docs/e261-protocol.md) ／ [実測と採否](../../docs/e261.md) ／ [発注順](../../examples/e261/manifest.json)

* 6674a68 で生産コード、c63edf9 で注文と条件、9c77613 で測定を固定。a は開始71、b は83。別担当が注文の作成と検査の独立審査を分担。制御担当は全24運転終了後に開封した。
* a3d979f で[校正](calibration.json)、[運転](campaign.json)、[正式受入](results.json)、[各版と費用](production.json)、[独立集計](production-score.json)、[得失](movement.json)、[観測と活動の照合](decisions.json)、[担当](duties.json)、[担当の独立集計](duties-score.json)、[改変拒否と復旧](challenges.json)を固定。各ZIPに実物、発注、応答、採否と観測の来歴。null は独立成績などが未観測。非公開入力と独立監査用の実装は隔離保管。
* 製本は12運転から異なる2本文を納品。[初稿で成立した本文](products/baseunita/q1/runs/dispatch/library.py.txt) ／ [担当先行83の本文](products/baseretuneb/q1/runs/dispatch/library.py.txt)。ロボットは[担当先行71の本文](products/baseretunea/q2/runs/dispatch/library.py.txt)のみ。各 dispatch に判断と許可を保存。
* [封印後の比較](../../docs/e261-contrast.md)。4d94ef9 → d23d222 [件数の判断と局所制作](contrast.json)、[独立集計](contrast-score.json)。ask は初稿を保持した原要求の読解、plain は発注の一致を確認した元の回答。73d98fa → 3b92a69 [初稿実物の編集](edit.json)、[独立集計](edit-score.json)。別費用、出荷なし。
* 生産コードと試験はE260と同一。[3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e260-v1、実験制御も戻す場合は cpe-e259-v1。

```sh
python3 -B verify_modeling.py e261
git diff --exit-code c63edf9 cpe-e261-v1 -- cpe tests examples/e261 docs/e261-protocol.md bench_studio.py studio_evidence.py exam_studio.py
```
