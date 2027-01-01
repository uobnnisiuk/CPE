# E257　出力別制作から共有へ進めたか

[事前条件](../../docs/e257-protocol.md) ／ [実測・採否](../../docs/e257.md) ／ [発注順](../../examples/e257/manifest.json)

* da3dcd2で生産コード、10156edで未使用注文と条件、f6fc873で測定コードを固定。標準4B、aは71、bは83。制御担当は全24運転終了後に注文と結果を開いた。注文作成と独立検証を分担。
* 7ee7b5cで[校正](calibration.json)、[運転](campaign.json)、[正式受入](results.json)、[費用と各版](production.json)、[成立条件の得失](movement.json)、[独立照合](production-score.json)、[観測と制御](decisions.json)、[単独担当](duties.json)と[その照合](duties-score.json)、[改変拒否と復旧](challenges.json)を固定。ZIPには各運転の原要求、発注と回答、観測、来歴、採否。独立QA入力と別担当の追加照合は隔離保管。
* 割引の納品本文は[開始71](products/baseunita/q2/runs/dispatch/library.py.txt)と[開始83](products/baseunitb/q2/runs/dispatch/library.py.txt)の2種類。同じ開始の各6方式で一致。行先表示の正式納品なし。
* 生産コード・試験の差分がないE256から[3.12](python312.txt)と[3.14](python314.txt)を共用。公開照合は下記。独立試験を含む再照合は隔離保管側。切戻しは別作業先で cpe-e256-v1、今回の研究方式を含まない版は cpe-e255-v1。

```sh
python3 -B verify_modeling.py e257
git diff --exit-code 10156ed cpe-e257-v1 -- cpe tests examples/e257 bench_studio.py studio_evidence.py exam_studio.py
```

[第5枠の事後比較](../../docs/e257-contrast.md)は f220b97 で条件、101e1a0 で[発注と実物](contrast.json)を固定後に[独立集計](contrast-score.json)。0b8a195 で[適用範囲の追加観測と回収別版](probes.json)を固定後に[別版の独立集計](probes-score.json)。null は未観測。事後比較と追加観測は出荷に使用しない。
