# E290　結合と順序の判定

[条件](../../docs/e290-protocol.md) ／ [採否](../../docs/e290.md) ／ [実物](measures.zip) ／ [測定照合](comparison.json) ／ [受入](results.json)

3e4aaf7e で実装・発注を固定。全工程の実推論1件、封印後の独立2者。f4c6d2c4 で受入閉鎖。出荷0。研究担当による結合変更は事後診断。保存応答によるE288の照合は引数確定まで。[Python 3.12](python312.txt)・[3.14](python314.txt) 各1,314件。切戻しは別作業先に cpe-e289-v1 を展開。

```sh
python3 -B verify_modeling.py e290
git diff --exit-code 3e4aaf7e cpe-e290-v1 -- cpe tests examples/e290 docs/e290-protocol.md
```
