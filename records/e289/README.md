# E289　観測された値の組と集計範囲

[結果](../../docs/e289.md) ／ [固定条件](../../docs/e289-protocol.md) ／ [応答](measures.zip) ／ [比較](comparison.json) ／ [独立受入](results.json)

3116d8e4 で条件・実装を固定。既知1件を全て新規推論し、封印後の匿名2担当で審査。7f74452b で受入閉鎖。出荷0。E288の指定の照合だけは保存応答を使用。[3.12](python312.txt)・[3.14](python314.txt) 各1,314件。切戻しは別作業先で cpe-e288-v1。

```sh
python3 -B verify_modeling.py e289
git diff --exit-code 3116d8e4 cpe-e289-v1 -- cpe tests examples/e289 docs/e289-protocol.md
```
