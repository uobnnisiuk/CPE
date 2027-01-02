# E284　根拠を失わずに測定を指示する試験

[判断](../../docs/e284.md) ／ [事前条件](../../docs/e284-protocol.md) ／ [既知](results.json) ／ [新規](transfer/results.json) ／ [提出表と測定の対応](comparison.json)

E283操業開始版 1dd6d3b6 から別作業域で実装。24f73d85 で加工条件、d72823ba で全注文を固定。E283の全生産封印後に実推論。運転は [coverage](coverage.zip)、新規では [prior](transfer/prior.zip) と [coverage](transfer/coverage.zip)。3f69edb0 で受入を確定。2者の独立審査と通常の技術検査、納品版の再照合を維持。E282の資料照合に対する変更は操業の対象外。[Python 3.12](python312.txt) と [3.14](python314.txt) で各1,308件を4分割した。各検証はタグから再現し、切戻しは別作業先で cpe-e283-v1。

```sh
python3 -B verify_modeling.py e284
git diff --exit-code d72823ba cpe-e284-v1 -- cpe tests examples/e284 docs/e284-protocol.md study_review284.py
```
