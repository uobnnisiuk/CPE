# E265　未使用2注文と封印後の切り分け

[事前条件](../../docs/e265-protocol.md) ／ [実測と採否](../../docs/e265.md) ／ [順序と固定した原要求](../../examples/e265/manifest.json)

* 04f0460 で生産コードを固定。7994b28 で別担当の準備・確認を終えた注文と比較条件を固定。c494ff3 で測定を固定。a は71、b は83。標準4Bを使用。発注条件に注文固有の支援なし。
* 7b8df57 [運転](campaign.json) ／ [受入校正](calibration.json) ／ [受入と出荷](results.json) ／ [各稿の移動](movement.json) ／ [生産費用](production.json) ／ [独立集計](production-score.json) ／ [発注と観測](decisions.json) ／ [独立照合](decisions-score.json) ／ [担当](duties.json) ／ [担当の独立集計](duties-score.json) ／ [改変拒否と復元](challenges.json)。ZIPごとに原要求、実物、観測、発注、操作履歴を収録。
* 正式納品は[科学教室の予約集計](products/basepairworkb/q1/runs/dispatch/library.py.txt) 1件。[出荷許可](products/basepairworkb/q1/runs/dispatch/permit.json)。梱包は納品なし。独立受入完了後の追加監査初版は拒否通知を伴う依頼も旧依頼との完全一致を要求して停止した。初版と停止記録を保管し、別担当が通知の発動条件・本文、保持規則、実物、検査の対応を再計算する第2版で再監査。全24運転を確認した。追加監査約13秒。検査条件と出荷は不変。非公開検査、監査実装、運転原本は隔離保管。
* [追加診断](../../docs/e265-contrast.md)。269c740 → f880fe6 [梱包の対発注](boxes.json)と[独立集計](boxes-score.json)、de99cf9 [予約の接続と2要因](booking.json)と[独立集計](booking-score.json)。ccbcf38 → 19d384c [梱包の変更範囲](scope.json)と[独立集計](scope-score.json)、c40940f → c7dfa3d [単件観測の提示](split.json)と[独立集計](split-score.json)。null は未測定。全て追加出荷の対象外。
* 生産コードと試験はE264と同じ。[3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e264-v1、研究方式も戻す場合は cpe-e263-v1。

```sh
python3 -B verify_modeling.py e265
git diff --exit-code 7994b28 cpe-e265-v1 -- cpe tests examples/e265 docs/e265-protocol.md bench_studio.py studio_evidence.py exam_studio.py
```
