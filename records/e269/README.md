# E269　担当先行で条件を固定した未使用比較

[事前条件](../../docs/e269-protocol.md) ／ [結果と採否](../../docs/e269.md) ／ [固定した原要求と順序](../../examples/e269/manifest.json)

* 生産コード 0a8af6a、別担当の注文と受入目録を固定した比較 656a7ca4、集計 9d668fce。標準4B、区分A、a は71、b は83。6方式×2注文×2開始を固定展開先で運転した。
* a4dd4fd7 [運転](campaign.json) ／ [受入校正](calibration.json) ／ [受入・出荷](results.json) ／ [各版の比較](movement.json) ／ [生産費用](production.json) ／ [独立集計](production-score.json) ／ [活動判断](decisions.json) ／ [独立照合](decisions-score.json) ／ [担当](duties.json) ／ [担当の独立集計](duties-score.json) ／ [改変拒否・復元](challenges.json)。発注、操作、実物と観測は各ZIPに記録。未観測を null で表す。機械式数字表示を10運転で正式納品。異なる本文は2版。[71の納品物](products/baseunita/q2/runs/dispatch/library.py.txt) ／ [83の納品物](products/baseunitb/q2/runs/dispatch/library.py.txt)。
* 事前固定した別担当の追加監査でも2注文・全24運転・12アーカイブと費用・独立集計を確認。受入入力、対照実装、監査の実装と原本は隔離保管。
* 別担当の追加監査では納品2版の各11,005入力、両報告で全成立。再発注の判断は decisions の common が同じ発注・応答の数、shadow は初めて条件が変わった枠で相手を保持済みの場合だけの仮説。判定権限なし。
* [封印後の支援診断](../../docs/e269-contrast.md)。79e33e70で別活動の4発注を固定。[応答と工程内検査](activity.json)を 7cc0cc26 で固定後、[独立集計](activity-score.json)。407b08a7で追加指定し4f0b3996で固定した[回収別版](recovered.json)と[その独立集計](recovered-score.json)は別の診断。未使用の成績に加算しない。
* 生産コードと試験はE268と同一で、同じ回帰試験記録を使用。[Python 3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e268-v1、既知比較を含め戻す場合は cpe-e267-v1。

```sh
python3 -B verify_modeling.py e269
git diff --exit-code 656a7ca4 cpe-e269-v1 -- cpe tests examples/e269 docs/e269-protocol.md bench_studio.py studio_evidence.py exam_studio.py
```
