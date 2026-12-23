# E5 試行・検査・成果物

[結果と判定](../../docs/e5.md) · [事前条件](../../docs/e5-protocol.md) · [再現手順](../../docs/e5-service.md)

| 区画 | 母集団 | 保存内容 |
|---|---|---|
| [direct](direct) | 自然に失敗したE4の先頭工程10件 × 3条件 | [修復前後60版](direct/versions.zip)、[局所比較](direct/summary.json)。納品なし |
| [known/e4](known/e4)・[known/e5](known/e5) | 既知3件 × 2方式 | [補充数](known/e5/products/e5-alpha-71.zip)、[範囲外ID](known/e5/products/e5-delta-193.zip)、[利用料集計](known/e5/products/e5-foxtrot-193.zip) |
| [final/e4](final/e4)・[final/e5](final/e5) | 未使用4題 × 2 seed × 2方式 | [修復した日付計算](final/e5/products/e5-juno-193.zip)、[全改訂版](final/e5/versions.zip)、[独立採点](final/e5/scores.json) |
| [release](release) | 比較外の既定CLI確認 | [提供ZIP](release/delivery.zip)、[検証結果](release/verified.json) |
| [regression](regression) | 単体・回帰・切戻し | [候補版](regression/candidate.log)、[E4復帰](regression/e5-rollback.log)、[旧業務](regression/e5-regress.log) |

[比較判定](comparison.json) の performance_condition は性能条件と既知製品の維持までを評価する。安全試験・旧版の回帰は別判定。[台帳再生ログ](replay.log) と [保管者の再採点](rescore.log) を参照。

* ledgers.zip は各試行の原本。専用試験の case.json は初回不良品の由来と消費済み予算。注文全体にはG1、G2、実行状態、推論・検査・承認履歴、合格時にはG3、検証証跡、ゲートと許可を含む。timing.jsonl は注文外で計測した時間。局所試験は summary.json に区間時間を持つ。
* versions.zip は提出コードを推論応答と受入済み親から再構築したもの。注文全体のパスは 注文ID/工程/試行番号.py。親を含む検査対象のコードで、未合格のものもある。products は正式な提供物だけを原本から複製した。生成コードを通常の実行環境に直接取り込まない。
* changes.json は事後観測での項目別変化、修復費と戦略。summary.json は集計。scores.json は公開・非公開の判定と試験数。非公開例の内容は含まない。局所試験のモード名 e5 は探索時の再構成単独。注文全体の e5 は条件別選択を含む。
* 探索台帳の summary.repairs は通常注文のループ内カウンタのため0。直接試験の実績はRepair指令、実推論、検査と新版を照合して1試行を数えた。実行結果に応じた試行の除外はない。

## 台帳を読む例

```sh
unzip -p records/e5/final/e5/versions.zip e5-juno-193/day_of_year/1.py
unzip -p records/e5/final/e5/versions.zip e5-juno-193/day_of_year/2.py
unzip -p records/e5/final/e5/ledgers.zip e5-juno-193/events.jsonl
unzip -p records/e5/known/e5/ledgers.zip e5-delta-193/g3.json
```

日付計算は12番が初回案、15番が契約違反の観測、17番が修復指令、20番が修復案、23番が再検査結果の判断、25番が工程合格。33番の証跡、35番の品質ゲート、38番の許可を経て41番で提供した。範囲外IDは17番と34番で各1回修復。25番で確定した親の版を子が維持し、42番で子が合格、58番で提供した。
