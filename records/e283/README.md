# E283　照合と切戻し

[報告](../../docs/e283.md) ／ [配分](../../examples/e283/decision.json) ／ [実生産の固定条件](../../docs/e283-protocol.md)

* cpe-e282-v1 が基準。1dd6d3b6 で受注と操業を固定。受付と別担当で公開8、非公開48を照合し、[正負対照](calibration.json)を確認。各方式のZIPには全推論と試行を保存。[判定](results.json)を62e6afd7で閉じ、受入条件と別の独立再検証でも全件の否決が一致した。追加監査の出荷対象は0。[上位への利用](use.json)も0。
* [各稿の二つの成立数](limits.json)は5d1e6bc1。74e078bd で支援版と[公開結果](layout.json)を固定し、続いて[独立成立数](layout-score.json)を照合。納品への付替えなし。元の検査内容、別担当の実装は非公開。
* [3.12](python312.txt) ／ [3.14](python314.txt) はE282と同一の生産コード・試験で得た回帰結果を共用。切戻しは別作業先で cpe-e282-v1 を展開。公開検証は再推論なし。別管理の検査を照合する場合のみ非公開基準を使う。

```sh
python3 -B verify_modeling.py e283
git diff --exit-code 1dd6d3b6 cpe-e283-v1 -- cpe tests examples/e283 study_use283.py study_invest283.py
git diff --exit-code 74e078bd cpe-e283-v1 -- study_layout283.py records/e283/layout.json
```
