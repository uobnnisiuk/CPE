# E263　実生産と、原因に関する封印後の比較

[固定条件](../../docs/e263-protocol.md) ／ [結果と採否](../../docs/e263.md) ／ [発注順](../../examples/e263/manifest.json)

* b5f84f2 で生産コード、9309d5d で未使用2注文と比較条件、dfb8cfc で測定方法を固定。a は71、b は83。別担当が注文を作成し、もう一人が受入検査を確認。制御担当は全24運転後に開封した。
* a7019c3 で[校正](calibration.json)、[運転](campaign.json)、[受入と出荷](results.json)、[活動別の費用](production.json)、[独立集計](production-score.json)、[各稿](movement.json)、[原因調査の機会と実際の発注](decisions.json)、[担当](duties.json)、[担当の独立集計](duties-score.json)、[改変拒否と復旧](challenges.json)を固定。各 ZIP に発注・応答・実物・判断の来歴。非公開の検査と検証実装は隔離保管。
* 織物で10運転、異なる5本文を納品。[局所71](products/baseunita/q2/runs/dispatch/library.py.txt) ／ [局所83](products/baseunitb/q2/runs/dispatch/library.py.txt) ／ [担当先行71](products/baseretunea/q2/runs/dispatch/library.py.txt) ／ [担当先行83](products/baseretuneb/q2/runs/dispatch/library.py.txt) ／ [対発注と回収83](products/basepairworkb/q2/runs/dispatch/library.py.txt)。各 dispatch に出荷の根拠と許可を保存。プリンター修理の出荷はない。
* [支援診断の順序](../../docs/e263-contrast.md)。f4f1311 → ace06cd [拒否と役割を伝える別発注](after.json)、[独立集計](after-score.json)。e149942 [変更箇所を研究側で指定](boundary.json)、[独立集計](boundary-score.json)。2e70c6c [追加応答の回収と統合](join.json)、[独立集計](join-score.json)。各独立集計の配列は時間、引継ぎの順。null は未測定。全て正式受入の対象外。
* 生産コードと試験はE262から変更なし。[3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e262-v1、研究制御も戻す場合は cpe-e261-v1。

```sh
python3 -B verify_modeling.py e263
git diff --exit-code 9309d5d cpe-e263-v1 -- cpe tests examples/e263 docs/e263-protocol.md bench_studio.py studio_evidence.py exam_studio.py
```
