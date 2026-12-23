# E6 生産記録

[研究報告](../../docs/e6.md) · [評価条件](../../docs/e6-protocol.md) · [再現手順](../../docs/e6-service.md)

[集計と採否条件](results.json) には summary、対ごとの比較、注文単位の時間・消費・初回応答のハッシュ・分担・修復中の保持・事後判定を収めた。[旧版集計](history.json) はE4とE5の公開記録を使用。

| 記録 | 版と対象 |
|---|---|
| [予備運転](pilot.zip) | 569f430。整数列を2工程で実装。公開QAのみ |
| [既知回帰](known.zip) | E5タグと 31b951a の各3件。独立合格3件と2件 |
| [実験A](specified.zip) | 同上、指定済みIF。各6件中4件と5件 |
| [実験B](external.zip) | 31b951a、外部要求のみ。単工程と分割が各6件合格 |
| [提供物](products) | 独立合格した比較・回帰の26件。各台帳の delivery.zip と同じバイト列 |
| [実装確定後の再生産](release.zip) | 90c0263。既知3件。両既定はCLI、明示した分割はsubmit。運転成績から分離 |
| [監査](audit.log)・[回帰と再採点](regression) | 保存応答による再生、独立受入判定の照合、旧方式への切戻しを含む |

3つの比較ZIPは方式別に settings.json、timing.jsonl、grade.json、runs/注文ID/ を含む。grade.json の first_public と first_private は初版、public と private は出荷版。NotRun は未成立。各注文にはG1、承認済みならG2、組立完了時にG3がある。events.jsonl の Inference は実際の指示と応答、Tested は判定、Assessment と Repair は欠陥と処置、StageAccepted は確定版を示す。未出荷の初版や途中応答を出荷物として使わない。非公開の採点入力・期待値は収録していない。

## 一例　試合記録の集計

[発注](../../examples/e6/external/quartz.json) · [G1](example/g1.json) · [G2](example/g2.json) · [G3](example/g3.json) · [工程状態](example/instance.json) · [全イベント](example/events.jsonl) · [製品ZIP](products/partition-quartz-71.zip)

```mermaid
flowchart LR
    subgraph G2["partition-quartz-71 の承認工程"]
        a["part_1 勝数"] --> c["compose 統合"]
        b["part_2 引分数・敗戦数"] --> c
        c --> q["qa 外部API検査"]
    end
```

part_2 の初版は整数を文字列化した。公開例で検出し、同じ工程の2回目に解消。part_1 の版を保持した。Loop試行を依存辺に加えていない。全記録は次のように読める。

```sh
unzip -p records/e6/external.zip partition/runs/partition-quartz-71/first.py
unzip -p records/e6/products/partition-quartz-71.zip solution.py
unzip -p records/e6/external.zip partition/grade.json
```

生成コードは隔離された検査器で扱う。比較台帳のリプレイで用いた保存応答を新しい実推論として計上しない。
