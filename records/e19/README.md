# E19　成果物と検証経路

[研究報告・再現手順](../../docs/e19.md) ／ [受入条件](../../docs/e19-protocol.md) ／ [独立採点](../../docs/e19-grading.md) ／ [E17の製品](../e17/README.md) ／ [E18の製品](../e18/README.md)

| 新規の注文 | 提供した製品 | 原資料 |
|---|---|---|
| 講演字幕 | [候補選定・3品](final/products/caption.zip) | [CSV](../../examples/e19/caption.csv) |
| 研修企画 | [複数上限・3品](final/products/workshop.zip) | [CSV](../../examples/e19/workshop.csv) |
| 図書室の貸出 | [照合と調査案・6品](final/products/librarylog.zip) | [ZIP](../../examples/e19/librarylog.zip) |
| 劇場予約 | [照合と調査案・6品](final/products/ticketsales.zip) | [ZIP](../../examples/e19/ticketsales.zip) |

[既知10件の集計](pilot/results.json) ／ [両版の20台帳](pilot/traces.zip) ／ [新規4業務の集計](final/results.json) ／ [両版4巡の32台帳](final/traces.zip)。発注は[実験スクリプト](../../bench_e19.py)、判定は[再監査](../../audit_e19.py)で分離。ZIPには全注文のG1・G2・G3、実行イベント、使用設備、検査、出荷許可と提供製品を保存。productsは各注文の同一納品物を1部ずつ収録する。

## 試験ログ

* [生産前の小規模全列挙・異常試験](regression/control.log) ／ [受入器の独立検算と対照](regression/independent.log) ／ [予備](regression/pilot.log) ／ [本比較](regression/final.log)
* [Python 3.12](regression/3.12.3.log) ／ [Python 3.14](regression/3.14.11.log) ／ [E1〜E3](regression/e1-e3.log) ／ [E4〜E19](regression/regression.log) ／ [旧版の別配置](regression/rollback.log)
* [現行版CLIでの24件の製品指紋](regression/cli.json) ／ [3.12での再発注と再採点](regression/cli.log) ／ [3.14での再発注と公開例の再検証](regression/cli314.log) ／ [実LLM注文の台帳・出荷・採点](regression/generation.zip)。非公開例と参照データは含まない。
