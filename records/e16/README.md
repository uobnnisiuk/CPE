# E16　生産記録と独立受入

[研究報告](../../docs/e16.md) ／ [評価条件](../../docs/e16-protocol.md) ／ [検査の準備](../../docs/e16-grading.md) ／ [前段の選定](../e14/README.md) ／ [前段の照合](../e15/README.md)

| 試験 | 生産の実行 | 製品 | 集計と証跡 |
|---|---|---|---|
| 開発 | 既知4業務、各2巡、2版で16件 | [ソフトウェア試験](pilot/products/build.zip)・[水質調査](pilot/products/water.zip)・[診療時間](pilot/products/clinic.zip)・[配送](pilot/products/freight.zip) | [集計](pilot/results.json)・[台帳一式](pilot/traces.zip) |
| 独立確認 | 新規2業務、各5巡、2版で20件 | [漂着物回収](final/products/coast.zip)・[合唱練習](final/products/choir.zip) | [集計](final/results.json)・[台帳一式](final/traces.zip) |

各ZIPはCPE自身が提供したもの。全巡の同一性を確認し、製品リンクは各業務1部。全件の個別記録は台帳のfinal/runs、順序と時間はfinal/times.json。検査で参照可能な値のバイト数は生産後の復元値。[監査](../../audit_e16.py)は各実装のGit版を事前の[実行順](../../bench_e16.py)から復元し、元資料・工程・許可・製品と[独立採点](../../grade_e16.py)を照合する。

## 回帰検証

* [Python 3.12.3](regression/3.12.3.log) ／ [3.14.11](regression/3.14.11.log) ／ [監督制御の異常試験](regression/exceptions.log) ／ [独立採点器の対照試験](regression/intake.log)
* [E1〜E3](regression/e1-e3.log) ／ [E4〜E16](regression/regression.log) ／ [E13再採点](regression/recheck13.log) ／ [旧タグの再展開](regression/rollback.log)。保存済みの不合格・判定不能も元の判定のまま再現する。
* [予備監査](regression/pilot-audit.log) ／ [本試験監査](regression/final-audit.log) ／ [E16のCLIで新規発注した10件](regression/cli.json) ／ [生成業務の受注から提供までと独立採点](regression/generation.zip) ／ [照合結果](regression/cli.log)。生成用の非公開テストと参照表は収録しない。
