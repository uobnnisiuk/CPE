# E279　未使用2注文と出荷判断

[実測と判断](../../docs/e279.md) ／ [固定した比較](../../docs/e279-protocol.md) ／ [受注目録](../../examples/e279/manifest.json)

* 基準 cpe-e277-v1。実装 540f9347、受入目録・事前条件 9bbcbef8。目録の固定とE278の既知結果の開封を分けた。操業に使わなかった比較先と独立検査は公開しない。
* [担当先行の運転](baseretunea.zip)、[予約](comparison.json)、[費用](cost.json)、[受入と出荷](results.json)、[受入校正](calibration.json) を 8bbed032 で保存。追加経路なし。両方未納。独立採点を後続制作に使わない。[各稿の独立成立数](cost-score.json)。
* [封印後の比較](scope.json)を 67e96a98 で固定し、[独立成立数](scope-score.json)を照合。自転車は上昇量と頂上、背番号は印刷枚数と要連絡の順。追加観測と変更方法は研究担当が指定した。運転、正式受入の履歴は保持する。
* [Python 3.12](python312.txt) ／ [3.14](python314.txt) はE278と同一の生産コード・試験での共通結果。切戻しは別作業先で cpe-e278-v1。公開再検証は推論を伴わない。

```sh
python3 -B verify_modeling.py e279
git diff --exit-code 9bbcbef8 cpe-e279-v1 -- cpe tests study_fork274.py study_start276.py study_report276.py examples/e279
```
