# E4 実生産と検査の記録

[研究報告](../../docs/e4.md) · [比較条件](../../docs/e4-protocol.md) · [再現手順](../../docs/e4-service.md)

| 区画 | 入力と記録 |
|---|---|
| [pilot](pilot) | [選定](pilot/selection.log)、構造化計画の試行、[見出し索引](pilot/delivery.zip)、予備操業4件、[測定中断](pilot/interrupted.zip)。本集計から除外 |
| [main](main) | [6課題](../../examples/e4/main) × 2 seed × A/B。台帳24件、[提供した全10件](main/products)、[独立受入](main/scores.json)、[集計](main/summary.json) |
| [discovery](discovery) | 不具合を見つけた1件の再試験。[旧](discovery/prefix-v1) と [新](discovery/bound-v2) を比較 |
| [holdout](holdout) | 変更の確認に取っておいた[3課題](../../examples/e4/holdout) × 2 seed。[旧](holdout/prefix-v1) と [新](holdout/bound-v2) |
| [post](post) | 採用後に本比較のB群全12件を再実行した事後観測。初期の対照比較には含めない |
| [release](release) | 研究版CLIの補充数は [停止](release/failed.zip)、範囲外IDは [提供](release/delivery.zip)。公開再検査と事後採点を保存 |
| [fault](fault) | 最初のコード生成だけ出力上限を2にする別枠の障害試験。[注入方法](../../fault_e4.py) と [推論・再検査](fault/ledger.zip) |
| [regression](regression) | 旧業務での生産、異常系と旧タグ復帰、単体試験 |

各比較区画に settings.json、timing.jsonl、ledgers.zip、scores.json、summary.json を保存。製品があれば products に原本と同じZIPを複製した。各ZIPの solution.py は試験用の生成コード。作業環境へ直接インストールしない。初回案 first.py は不合格を含む。非公開試験は正本に含めず、判定・試験数・入力のハッシュを保存した。

## 推論から出荷までを読む

```sh
unzip -p records/e4/main/ledgers.zip b-foxtrot-193/g2.json
unzip -p records/e4/main/ledgers.zip b-foxtrot-193/events.jsonl
unzip -p records/e4/main/products/b-foxtrot-193.zip solution.py
unzip -p records/e4/main/ledgers.zip b-delta-71/events.jsonl
python3 -B replay_e4.py
```

* b-foxtrot-193 は台帳6番の推論が工程案、7番が承認G2。11・19番が親と子の実推論。19番の message に親の実装がある。出力整形は確定済み親と一致する重複の除去。14・22番が公開試験、16・24番が工程合格。26番がG3、30番がQA試験、32番が証跡、34番がゲート、37番が許可、40番が提供。各確定直前にGOVの認可がある。
* b-delta-71 は16番で親が合格、23番に欠陥、24番に合格した親の版を保った修復指令、26番に欠陥付き推論要求、30番で同じ欠陥、31番で停止。b-echo-71 でも24番で正常な親を維持した。b-foxtrot-71 は6番の計画のヒントに別名が入り、15・22番で関数集合の不一致。工程案の構造検査に通ってもヒントの意味が正しいとは限らない。
* events の Inference はコンテキスト、応答、seed、消費、プロンプト版を記録する。テンプレートを含む実際の文字列は当該ソースの Local.prompt で復元できる。非公開採点は工程記録に書き戻さない。timing の first は生産時の無修正提供を表す。初回独立合格の分子には scores の first を使用する。
* [監査](../../audit_e4.py) は入力版、順序、推論と計測、製品の再結合、ゲートと許可、採点論理を照合する。[再生](../../replay_e4.py) は [保存時の判定](replay.log) に加え、全提供物の公開検査と当時の版でのB群の検証を繰り返し、非公開入力のハッシュ表を照合する。実時間の追試には実機が要る。

## 再採点と回帰

[保管側の再採点ログ](rescore.log) には非公開試験そのものを含めない。53件は当初の24件、発見事例2件、未使用課題12件、採用後12件、単独CLI 2件、障害1件である。中断した最初の計測と選定課題は含めていない。[旧ライン回帰](regression/e4-regress.log) の38件は従来の設備交換試験で別集計。保全の入力や非公開テストは保管者の領域に残す。
