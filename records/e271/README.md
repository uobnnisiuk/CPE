# E271　完成までの作業を見直す未使用比較

[固定条件](../../docs/e271-protocol.md) ／ [運転結果と採否](../../docs/e271.md) ／ [注文と順序](../../examples/e271/manifest.json)

* 生産側 2d98c924、照合 369cd59f、注文と受入の識別子を固定した比較 35d98aaa。区分A、標準4B、a は71、b は83。別担当の注文・受入と事前の対照確認を経て、凍結展開先で6方式×2注文×2開始を運転した。
* b92807c1 [運転](campaign.json) ／ [受入校正](calibration.json) ／ [正式受入](results.json) ／ [各版の比較](movement.json) ／ [生産費用](production.json) ／ [独立集計](production-score.json) ／ [活動判断](decisions.json) ／ [判断と独立成績](decisions-score.json) ／ [担当](duties.json) ／ [担当の独立集計](duties-score.json) ／ [台帳の改変拒否・復元](challenges.json)。各ZIPに発注、応答、操作、実物、観測を記録した。未測は null。decisions の common は最初の相違までの発注・応答数。final の部品判定は同じ本文・出所に限る。組立後に改名した場合は元の実物とG3の回収記録を確認する。
* 受入済みの[運河の水深・欠測記録](products/baseunitb/q1/runs/dispatch/library.py.txt)と[フットサルの勝点・無敗チーム](products/baseretuneb/q2/runs/dispatch/library.py.txt)。全24運転・12アーカイブを別担当が準備した監査でも確認。正式納品は5運転と10運転。異なる本文は2版と6版。追加監査でも各9,486、10,915入力で両報告が全成立。検査入力、対照実装、監査本体は隔離保管。
* [封印後の支援診断](../../docs/e271-contrast.md)は ea8db949 で対象と手順を固定。E251とE271の[追加3発注](reuse.json)を aa802f03 で固定後、[独立再採点](reuse-score.json)。未使用の成績と費用に加算しない。
* 生産側と回帰試験はE270と同じ。[Python 3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e270-v1、既知比較を含める場合は cpe-e269-v1。

```sh
python3 -B verify_modeling.py e271
git diff --exit-code 35d98aaa cpe-e271-v1 -- cpe tests examples/e271 docs/e271-protocol.md bench_studio.py studio_evidence.py exam_studio.py
```
