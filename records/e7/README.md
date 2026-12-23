# E7　検査記録と製品

[研究報告](../../docs/e7.md) · [事前規則](../../docs/e7-protocol.md) · [設置と再現](../../docs/e7-service.md)

| 記録 | 内容 |
|---|---|
| [checkpoint.json](checkpoint.json) | 非公開の既知不合格から1試行ずつ実推論した匿名集計。原資料、台帳、推論、生成物は別保管 |
| [comparison.zip](comparison.zip) | 新規4題×5方式。各方式の settings、timing、grade、各注文の runs。失敗・未出荷をすべて収録 |
| [results.json](results.json) | summary、comparison、runs。試行ごとの変化は changes。各件はナノ秒、総括の時間は秒 |
| [release.zip](release.zip) | E6既知課題の実機回帰4件。release.json が費用・照合、grade.json が独立採点、runs に全工程の台帳 |
| [quartz.zip](quartz.zip) | NetworkXを使い提供した製品。serial、fieldの提供品とバイト一致。入力は[こちら](../../examples/e6/external/quartz.json) |
| [sources.json](sources.json) | 当初候補のコミットと参照ファイルのSHA-256。実行した任意依存は[固定表](../../requirements-e7.txt)を参照 |

## 検証種別

* [比較時点の再生](regression/audit.log) はE6と比較コードをGitから復元し、同一の生成要求に保存応答を使用した。制御履歴、使用量、公開検査、出荷禁止の照合を含む。
* [採点側での再検証](regression/recheck.log) はE7最終実装での再生、独立した採点用データでの再検査と、E6比較30件をE7の標準設定で再生した結果。非公開例を公開せずに検証可能な範囲は[手順書](../../docs/e7-service.md)に記載した。
* [E1～E3](regression/e1-e3.log) は既存業務の生産、出荷・拒否、障害時の設備交換、以前の製品とのバイト照合。[E4～E6](regression/e4-e6.log) は保存応答の再生・公開判定・試験用検査器の確認。
* [Python 3.12.3](regression/py312.log) と [3.14.11](regression/py314.log) は別の仮想環境で同じ試験を実行した。[E6復帰](regression/e6-rollback.log) は基準コミットの別クローンで実行した検証の要約。
* [アダプタの操作試験](regression/resources.log) は [Python監査フック](../../probe_e7.py) で読み込みと最小限の操作を観測した。OS全体や実推論通信は対象外。
* 新しい実推論は直接修復3回、新規比較20注文、既知回帰4注文。注入試験、旧台帳の再生や再検査は別集計。

## 台帳を読む

```sh
unzip -p records/e7/comparison.zip field/runs/field-willow-71/events.jsonl
unzip -p records/e7/release.zip runs/release-networkx/g2.json
unzip -p records/e7/release.zip runs/release-networkx/g3.json
unzip -p records/e7/release.zip grade.json
unzip -p records/e7/quartz.zip solution.py
```

注文単位で PluginSet、G1、G2、Inference、Generated、Tested、Assessment、Repair、StageAccepted、G3、独立検査、出荷許可を対応付ける。途中で停止した場合は未到達のオブジェクトが存在しない。初版を組み立てられたときだけ first.py がある。生成物は未信頼であり、再生時も隔離検査を経由する。
