# E268　担当先行の同一発注機会

[事前条件](../../docs/e268-protocol.md) ／ [成績](../../docs/e268.md) ／ [横断調査](../../docs/e268-review.md)

* E267 28b566f基準。0a8af6aで[再発注枠の全件調査](window.json)と比較を固定。aは71、bは83、supplyはその時点で保持していた公開全成立の相手の取得枠。nullは該当なし。
* b94b240で[新規の9応答](conditions.json)と[組立・採否](choice.json)を固定。[独立集計](choice-score.json)は封印後。ここでの納品なし。受入入力・参照実装は別管理。
* actual はその案の公開成立、taken は初回を置き換えたか（initialは比較元）、retained は差戻し後、public はその部品と相手を接続した公開成立。件数ゼロと未観測を区別。initial の組立は両担当が揃った時点での比較用。repeat は同じ再掲を再取得した2件に限る。採点対象は単作案ではなく保持規則適用後の組立版。
* [Python 3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e267-v1。既存応答と新規の記録から追加推論なしで検証する。

```sh
python3 -B verify_modeling.py e268
git diff --exit-code 0a8af6a cpe-e268-v1 -- cpe tests
```
