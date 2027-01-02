# E275　担当先行での作業素材の利用機会

[事前条件](../../docs/e275-protocol.md) ／ [採否](../../docs/e275.md) ／ [注文と順序](../../examples/e275/manifest.json)

* 1f4196b0 で未使用3注文、開始71、各5枠と該当時だけの比較を固定。運転を実行するコードはE274と同じ。予備の3目録は隔離保管。通常運転での[分岐予約](comparison.json)は全3件が null。独立QA前に固定した記録一覧の SHA256 は 47991e661d7fcbaa7cbf201b12abce774560e71f8b06b85b76dcd437fdf977cd。
* 40c3d8ff [運転](campaign.json) ／ [発注・実物・G3の原本](baseretunea.zip) ／ [費用と各担当の利用](cost.json) ／ [校正](calibration.json) ／ [各稿の独立成績](cost-score.json) ／ [正式判定](results.json)。独立成績の null は未測。受入と追加監査の非公開資料は隔離保管。
* [納品した会議候補日・連絡先の実装](products/baseretunea/q1/runs/dispatch/library.py.txt) ／ [出荷許可](products/baseretunea/q1/runs/dispatch/permit.json)。別担当が準備した追加監査で9,800入力に一致。
* [Python 3.12](python312.txt) ／ [3.14](python314.txt) は同一の生産側・試験を固定したE274の結果を利用した。切戻しは別作業先で cpe-e274-v1、計測導入前は cpe-e273-v1。

```sh
python3 -B verify_modeling.py e275
git diff --exit-code 1f4196b0 cpe-e275-v1 -- cpe tests examples/e275 study_fork274.py study_compare274.py bench_studio.py studio_evidence.py exam_studio.py
```
