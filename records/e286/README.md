# E286　実測への復帰

[条件](../../docs/e286-protocol.md) ／ [研究記録](../../docs/e286.md) ／ [全原応答](measures.zip) ／ [照合](comparison.json) ／ [出荷判断](results.json)

E285受入閉鎖 956d8d15 の後、01c1531d で実装・条件を固定。5e8b88f0 で受入判定を閉鎖。全件を新規推論。初回応答の同一性はプロンプト・応答と上限を含み、時刻を含まない。外部供給なし。意味の独立審査は2担当、正式出荷0。[3.12](python312.txt)・[3.14](python314.txt) 各1,310件。切戻しは別作業先で cpe-e285-v1。

```sh
python3 -B verify_modeling.py e286
git diff --exit-code 01c1531d cpe-e286-v1 -- cpe tests examples/e286 docs/e286-protocol.md
```
