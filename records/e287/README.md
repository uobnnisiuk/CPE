# E287　表と説明の再照合

[条件](../../docs/e287-protocol.md) ／ [全体の評価](../../docs/e287.md) ／ [実推論](measures.zip) ／ [比較](comparison.json) ／ [出荷判断](results.json)

基準 cpe-e286-v1。b0207266 で凍結し、同一の既知依頼1件を新規推論。匿名の2担当が独立審査。ead1bcf7 で閉鎖、出荷0。元の非公開基準と審査理由は公開物に含めない。実装の[3.12](python312.txt)・[3.14](python314.txt) 各1,311件。切戻しは別作業先で cpe-e286-v1。

```sh
python3 -B verify_modeling.py e287
git diff --exit-code b0207266 cpe-e287-v1 -- cpe tests examples/e287 docs/e287-protocol.md
```
