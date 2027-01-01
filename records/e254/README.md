# E254　既知の受渡し比較と横断再集計

[事前条件](../../docs/e254-protocol.md) ／ [結果・採否](../../docs/e254.md) ／ [横断調査](../../docs/e254-review.md)

* bb7087aで生産経路・試験・再演条件、1589329で[公開条件での選択と版](receiver.json)を固定。その後で[独立再照合](receiver-score.json)。null は検査不能。過去の注文、入力、実推論、検査、採否は元の記録に戻れる。封印後に旧方式の来歴・一致の検証を補強し、公開再演結果の全バイト一致を確認した。既知診断で出荷なし。
* [22注文の再集計](loss.json)は既存の公開記録のみ。[3.12](python312.txt) ／ [3.14](python314.txt)。公開分の確認は次のとおり。独立試験の再集計は隔離保管側に限る。切戻しには別の作業先で cpe-e253-v1 を使用する。

```sh
python3 -B verify_modeling.py e254
git diff --exit-code bb7087a cpe-e254-v1 -- cpe tests docs/e254-protocol.md
```
