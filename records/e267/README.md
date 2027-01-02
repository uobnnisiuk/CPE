# E267　未使用評価と残る仕事の切り分け

[事前条件](../../docs/e267-protocol.md) ／ [結果と採否](../../docs/e267.md) ／ [固定した原要求と順序](../../examples/e267/manifest.json)

* 生産コード 00c92292、別担当の注文と受入目録を固定した比較 b245ebad、集計 8866246b。標準4B、区分A、a は71、b は83。6方式×2注文×2開始を固定展開先で運転した。
* a96fa647 [運転](campaign.json) ／ [受入校正](calibration.json) ／ [受入・出荷](results.json) ／ [各版の比較](movement.json) ／ [生産費用](production.json) ／ [独立集計](production-score.json) ／ [活動判断](decisions.json) ／ [独立照合](decisions-score.json) ／ [担当](duties.json) ／ [担当の独立集計](duties-score.json) ／ [改変拒否・復元](challenges.json)。発注、操作、実物と観測は各ZIPに記録。未観測を null で表す。正式納品なし。
* 事前固定した別担当の追加監査でも2注文・全24運転・12アーカイブと費用・独立集計を確認。受入入力、対照実装、監査の実装と原本は隔離保管。
* [封印後の診断](../../docs/e267-contrast.md)。99d62e38 で既設の[通常担当先行](plain.json)と[対発注](microphones.json)を固定、44e91ef9 で[成立範囲の確認](boundary.json)を指定した。[同じ枠の照合](plain-check.json) ／ [通常担当先行の独立集計](plain-score.json) ／ [対発注の独立集計](microphones-score.json)。a82f84c9 で公開結果を固定後に再採点した。通常担当先行71の追加8,770入力は両報告で全成立。再演も新規推論も研究担当が比較を選んだ支援診断。出荷権限なし。
* 生産コードと試験はE266と同一。[Python 3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e266-v1、研究経路を含め戻す場合は cpe-e265-v1。

```sh
python3 -B verify_modeling.py e267
git diff --exit-code b245ebad cpe-e267-v1 -- cpe tests examples/e267 docs/e267-protocol.md bench_studio.py studio_evidence.py exam_studio.py
```
