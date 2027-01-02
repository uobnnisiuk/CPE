# E270　完成までの残存作業を既知の記録で検証する

[事前条件](../../docs/e270-protocol.md) ／ [担当別の来歴](../../docs/e270-review.md) ／ [比較・採否](../../docs/e270.md)

* 2d98c924 で研究用の制御、試験、[対象と分岐機会](panel.json)を固定。標準4B、区分A。a は71、b は83。ラベルは期、注文、開始。比較対象は各期の baseretune。E251・259・261・263・265・267・269 の各2注文。[組立と保持の照合](basis.json)は過去の運転ZIP、G3と担当記録を突合。
* [最初からの10運転](live.json)は発注・応答・時刻費用・実物の識別子。既存の18開始では同一発注でのみ応答を再利用した。[判断と利用経路](flow.json)は全28開始。common は同じ先行発注と応答の数、same は最終本文一致。after.roles の final は最終版に出所と本文がともに残ったもの。product は公開検査、[独立成績](flow-score.json)は f5dda749 で発注・利用経路を固定した後に集計。未測は null。独立の条件別原本は隔離保管。既知比較のため追加の正式納品なし。
* 公開原本から組立と未使用を再検証できる。発注の実際の範囲は、各期の baseretune と baseunit の先頭応答を含むZIPと live の calls で message、seed、maximum を比べる。単作と同じ本文、発注内容が同じでseedが異なる場合、受渡し後に変更した場合は区別する。
* [Python 3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e269-v1。固定版は上書きしない。

```sh
python3 -B verify_modeling.py e270
git diff --exit-code 2d98c924 cpe-e270-v1 -- cpe tests docs/e270-protocol.md study_route270.py
```
