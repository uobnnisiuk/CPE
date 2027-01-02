# E285　受渡し前の拒否を保全する

[固定条件](../../docs/e285-protocol.md) ／ [実測](../../docs/e285.md) ／ [原応答](measures.zip) ／ [費用と初回発注](comparison.json) ／ [受入](results.json)

基準 cpe-e284-v1。65ebc17f で実装・2件の再発注・受入基準を固定。956d8d15 で受入を閉鎖。両件とも測定の引数不適合。提出物なしのため意味審査の票数0。原応答はG3の製品として復活させず、推論記録として保持する。Python [3.12](python312.txt)・[3.14](python314.txt) 各1,309件を4分割。切戻しは別作業先で cpe-e284-v1。

```sh
python3 -B verify_modeling.py e285
git diff --exit-code 65ebc17f cpe-e285-v1 -- cpe tests examples/e285 docs/e285-protocol.md
```
