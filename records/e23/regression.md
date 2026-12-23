# 回帰と安全性の確認

隔離開発環境で実施。測定対象の生成制御コードは ef5ee73。別途、確認ワーカーの操作を3968d9eで再実行した。

| 範囲 | 実行・結果 |
|---|---|
| 全体 | Python 3.12.3 と 3.14.11 で依存検査正常、各232テスト合格。実行コマンドは `python3 -m pip check` と `python3 -B -m unittest discover -s tests` |
| 初号機・E1〜E3 | e3_reproduce.sh で独立作業領域に復元。38計測、CLI提供2件、拒否1件を照合。E2と両提供物一致。正常・障害試験で対照6/18、交換版18/18を再現。非公開D01入力は同梱していない |
| E4〜E6 | 隔離検査器18プローブはPass 3、Fail 14、Inconclusive 1で想定どおり。推論記録・修復・工程・出荷・拒否を保存時の版で再生 |
| E7〜E11 | 旧プラグイン、モデル・生成・修復比較、保存済み追加発注、非公開再採点を再検証。E10 CLI 4経路を含む |
| E12〜E19 | 複合業務、追加QA、工程選択、版管理、照合、選定を再検証。E12の試行12件、独立8件、比較20件、E16リリース10件を含む。E18初回の不採用と修正後の合格を両方再現 |
| E20〜E23 | 40実生産を両Pythonで公開再監査。管理側では追加回答・独立採点も再照合。過去の不採用と不合格を合格に変更していない |
| 追加CLI | [質問](check/ask.json)、[回答](check/answer.json)、[再生産](check/produce.json)、[事後検証](check/verify.json)。新ID・空の工場で配送間隔の提供品が比較試験のZIPとバイト一致。比較の分母から除外 |

異常注入は実推論成績から分離。旧工程の失効、親の指紋違い、不正な変更対象、未承認の指令、型違反、利用時間の超過、検査不能、承認前停止、回答の取り違えや台帳改変を拒否する試験を含む。試験の対象は信頼した設置と協調的な単一利用者。侵害された実行環境やOS利用者からの保護は対象外。

実行した旧版側の手順を以下に示す。E7・E8の再生のみ旧版依存を含む検証環境を使用する。非公開採点は管理者側の手順に限定する。

```sh
set -eu
sh e3_reproduce.sh "$NEW_WORK" "$D01" ef5ee7323bcd2d89939a037a87b64e9e90763065
python3 -I -B verify_worker_e5.py
for file in replay_e4 replay_e5 audit_e6 previous_e8 previous_e9 audit_e9 audit_e10 previous_e11 audit_series_e10
do
  python3 -B "$file.py"
done
python3 -B audit_e11.py --held "$HELD10" "$HELD11"
python3 -B audit_e12.py
python3 -B audit_e13.py --held "$HELD10"
for n in 14 15 16 17 18 19
do
  python3 -B "audit_e$n.py"
done
python3 -B release_e16.py --check --held "$HELD10"
```
