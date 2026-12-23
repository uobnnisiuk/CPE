# E10　生産記録と検査済み製品

[研究報告](../../docs/e10.md) · [採用基準](../../docs/e10-protocol.md) · [独立採点](../../docs/e10-grading.md) · [再現と切戻し](../../docs/e10-service.md)

## 生産結果

| 記録 | 対象 |
|---|---|
| [操業由来の注文](operations.json) | 2方式の実機生産と独立判定。集計のみ。注文・製品・台帳は非公開 |
| [選抜・主比較](results.json) · [全12注文の台帳](traces.zip) | 既知2件×2方式と新規4件×2方式。未完遂を含む。注文ごとのG1・G2・G3、試行・検査履歴、利用量、独立判定を照合 |
| [構造化出力の診断](diagnosis.json) | 保存応答4件に対する追加処理と検査。新規推論・出荷なし |
| [出荷前の追加検査](qa.json) | 同じ2つの保存応答で検査を追加する前後の4試験。既知の誤品と良品を区別 |
| [主比較後の集計](series.json) · [3注文の台帳](series.zip) | [別条件](../../docs/e10-followup.md)での既知3件への再発注。出荷なし |

### CPEが出荷し、別保管の検査でも合格した製品

* 新規の図形集計 [whole](products/main-whole-canvas.zip) と [literal](products/main-literal-canvas.zip)
* 選抜時の既知注文 [fleet](products/try-literal-fleet.zip) と [harbor](products/try-literal-harbor.zip)

製品は実際の出荷ZIP。含まれる生成コードは未信頼として扱い、再検査は隔離ワーカーで行う。独立検査の通過は全入力に対する証明ではない。

## 検証記録

* [注文・検査原票の突合](regression/order-check.log)と[台帳照合と独立再採点](regression/audit.log)、[追加探索の再採点](regression/extra.log)
* [CLI実機記録](regression/cli.json)と[再出荷・拒否の照合](regression/post.log)、[小規模入力の全列挙](regression/enumeration.json)
* [E1〜E3実行](regression/e1-e3.log) · [E4〜E9再検証](regression/e4-e9.log) · [E9への復帰](regression/rollback.log)
* [Python 3.12.3](regression/py312.log) · [Python 3.14.11](regression/py314.log)

履歴付き作業コピーのルートで次を実行する。保存応答を使って公開部分を照合し、記録された通信異常や締切到達を再現する。所要時間の再測定は行わない。非公開の期待値と操業データは含まれないため、独立採点をやり直すには[別保管の原票](../../docs/e10-service.md)が必要になる。

```sh
python3 -B audit_e10.py
python3 -B qa_e10.py
python3 -B diagnose_e10.py
python3 -B audit_series_e10.py
```
