# E266　既知の対発注可24運転から仕事を減らす

[手順](../../docs/e266-protocol.md) ／ [結果](../../docs/e266.md) ／ [担当内部の比較](../../docs/e266-scope.md)

* E265 c41bd25基準。cb8af7a6 事前条件、00c92292 生産制御固定。プリンター修理71を新規運転し[応答・費用・実物の照合値](repair.json)を取得。
* 52dd7c3d [発注ごとの既知比較](omit.json)と[範囲の比較](scope.json)を固定後、[担当別の独立集計](omit-score.json)。aは71、bは83。未観測は null。公開の成立から独立結果は推定しない。ここでの出荷はない。
* [Python 3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e265-v1。受入入力・実装を別管理する。

```sh
python3 -B verify_modeling.py e266
git diff --exit-code 00c92292 cpe-e266-v1 -- cpe tests
```
