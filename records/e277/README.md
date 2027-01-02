# E277　担当先行2運転と、封印後の適用範囲の診断

[実測・採否](../../docs/e277.md) ／ [事前条件](../../docs/e277-protocol.md) ／ [目録](../../examples/e277/manifest.json)

* 研究の基準は cpe-e275-v1。運転版 21f40b4a。受入目録・比較条件 b3b774be を独立採点前に固定。[両運転](baseretunea.zip)、[分岐の有無](comparison.json)、[費用](cost.json)、[受入と出荷](results.json) を 735fbf78 で保存。目録と通常運転は2件、比較先0件。実行前に準備した候補目録は非公開の再検証用保管に残す。
* [工房の納品本文](products/baseretunea/q2/runs/dispatch/library.py.txt) ／ [出荷判断](products/baseretunea/q2/runs/dispatch/decision.json) ／ [各版の独立成立](cost-score.json)。旧版と同じ独立QAを使用。照明の運転は未納。
* [封印後の照明の別版比較](scope.json)は 1d770887 で固定。続いて[独立成立数](scope-score.json)を再測定。左から区間と灯具番号の成立数。支援診断からの出荷はない。実生産に供給しない。
* [3.12](python312.txt) ／ [3.14](python314.txt) はE276と同一実装・試験での共通の回帰結果。切戻しは別作業先で cpe-e276-v1。以下は新しい推論を行わない。

```sh
python3 -B verify_modeling.py e277
git diff --exit-code b3b774be cpe-e277-v1 -- cpe tests study_fork274.py study_start276.py examples/e277
```
