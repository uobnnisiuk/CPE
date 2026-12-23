# E26　資産の成長、合成と再生産

[研究報告](../../docs/e26.md) ／ [全段階の費用・来歴・採否の再計算](growth.json) ／ [20件の個票](results.json) ／ [検証記録](verification/) ／ [再生手順](../../docs/e26-regression.md)

| 新規5件の結線 | 全工程・検査記録 | 推論なしの独立合格 |
|---|---|---:|
| 毎回設計 | [menu](menu/traces.zip) | 0 |
| 第1版 | [first](first/traces.zip) | 0 |
| 第2版 | [second](second/traces.zip) | 2 |
| 第2版と二項合成 | [compose](compose/traces.zip) | 4 |

[全20製品](products/)のうち、合成を許可した方式の製品は [果樹園](products/compose-frost.zip)、[編集](products/compose-backlog.zip)、[投票](products/compose-ballots.zip)、[滑空](products/compose-descent.zip)、[地域通貨](products/compose-clearing.zip)。各ZIPには生成した solution.py が入る。生成コードは未信頼として隔離検査する。

比較終了後に地域通貨の不足工程を再審査した。[由来](acquisition/proposal.json)・[再検査](acquisition/review.json)・[第3版](acquisition/edition.json)・[費用](acquisition/cost.json)。[第3版で再発注](repeat.zip) と [修正版での確認](smoke.zip) は独立受入を行った別枠の操業記録。非公開入力を含まない。

[教師の生産](../e24/README.md) と [最初の転用](../e25/README.md) も旧版のまま保存した。
