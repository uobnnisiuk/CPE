# E26　工程を蓄積して生産する手順

[採用範囲](e26.md) ／ [回帰と原実験](e26-regression.md) ／ [従来の制御構成図](e23-service.md)

## 境界

| 当初の機能 | 入出力と権限 |
|---|---|
| L4、GOV | 目的、制限、発注、追加検査、資産版を承認。設置側がモードを選ぶ。外部入力からコード、権限、プラグイン、資産パスを取得しない |
| DB | G1に発注と承認済み検査の指紋・資産版・ソースの版、G2に使用IDと型付き工程、G3に今回の行の由来と製品。別に製品ごとの検査証拠・許可、IMP提案・資産の検査記録、版別スナップショットを保存 |
| L3 / XRI / L0 | generative/transfer.py が公開5例から整数値ベクトルを作る。最大32資産。直接一致が一つだけなら単独で選ぶ。compose は直接一致0の出力ごとに異なる2資産の和と両方向の差を最大1488組照合。重複解を自動決定しない。Matcherは1注文1予約。L3は照合を再計算し、現役版と対象を確認 |
| L3 / Harness | 未決の出力だけを従来の有限探索と実モデルで選択。選択肢と回答の全対応を確認し、保護した出力の変更を拒否。完全一致なら計画推論0。名称・過去の期待値の表引きなし。合成全体の型、深さ、40節点上限、予算を再検証 |
| L2、L1 | 新しいG2を依存順に実行し共通演算は1回だけ生成。データとして保存した式から許可済みテンプレートで再生成。過去のPythonファイルは実行しない。E21の replan は別モード。今回の転用経路でQA不合格をヒントに再生成しない |
| QA、GOV、出荷 | 工程内5例と別プロセスでの最終17例を実行。事前承認、入力監視、停止、証拠、ゲート、許可、提供を維持。認定時の17例と新注文の17例は別。失敗時に弱い方式へ切り替えない |
| IMP、QA | 通常生産から分離。外部独立受入後に出力ごとに部分グラフを抽出し再検査。発注者名や正解表を展開先に持ち込まない。資産化自体は採否の提案。出荷と資産版承認は別 |

## 設置例

Linux x86-64、libseccomp、Python 3.12または3.14。新規依存なし。[既存モデルの設置](e9-service.md)に従い E9_Q40 と E4_SERVER に承認されたファイルを指定する。既存エンドポイントを使用しない。試験用の完全cloneのルートから、以下を同じシェルで実行する。発注UIの添付と request はそのまま。追加検査と承認値はサービス管理側の設定で、注文の任意項目にしてはならない。

```bash
set -eu
repo=$PWD
export PYTHONPATH="$repo"
work=$(mktemp -d)
cd "$work"
v1=18db3581e2fcc5dfb73725127f8671a503e51ac8e7293751dff378ee3a7c3a8e
v2=2947f17e3b89487a57a6152bfbf3f0e65d0f7656b7e8508a9591d2f0f549f0ca
python3 -B -m cpe.commission activate --root .cpe --approved "$v1" \
  --candidate "$repo/records/e24/acquisition/edition.json"
python3 -B -m cpe.commission activate --root .cpe --approved "$v2" \
  --candidate "$repo/records/e25/acquisition/edition.json"
unzip -q "$repo/records/e26/compose/traces.zip" qa/clearing.json
export CPE_GENERATIVE_LINE=q40/compose CPE_STOCK_SHA256="$v2"
export CPE_QA_CONTRACT="$work/qa/clearing.json"
export CPE_QA_SHA256=28884c53f51b2dfa4e28e7d47bf38fd9aec5c8f26ead49a1e5094abbf125fcf6
order="$repo/examples/e26/clearing.json"
python3 -B -m cpe.generative submit myorder --attachment "$order"
python3 -B -m cpe.generative verify myorder --attachment "$order"
```

q40/reuse は二項合成を行わない。どちらもCLIはモデルを準備する。推論回数0と起動費0を区別する。APIでは runtime.submit の route="single"、selection=plugins.Selection(harness="compose")、expected_attachment、assurance、expected_assurance、expected_stock を管理側で固定する。追加検査契約は contract が examples/1、attachment が発注原本バイト列のSHA-256、policy が公開例と重複しない12組の args と expected。発注ごとにレビュー済みの値を渡す。

## 次の操業から取得する

1. 成功した新規発注の封印を独立側で検証。少なくとも24の非公開例で独立受入を行い、[採点器](../grade_e26.py)と同じ形式の「実行ID → 判定記録」を発行する。業務ごとに検査内容の適切性を別途確認する。receipt のダイジェストは独立側から認証した経路で渡す。採点入力は渡さない。
2. 下記の propose は現行版の生産記録を再検証し、発注・判定・検査・製品の照合、式の抽出と再検査を行う。モデルの新規設計がない再出荷は対象外。初版で資産を使わなかった場合のみ親の指定を省略可能。実験記録のような過去の版は必ず当時のソースで検証する。
3. 管理側で proposal.json の出所、review.json の検査証拠・拒否、edition.json の内容と親、費用を審査する。新規品目で効果を確認するまで試験環境のみ。信頼された別設定に承認したダイジェストを記録し、新規注文の境界でのみ activate を実行する。承認値を候補ファイル自身から自動取得してはならない。

```bash
python3 -B -m cpe.commission propose --run .cpe/runs/myorder \
  --order "$order" --qa "$CPE_QA_CONTRACT" \
  --receipt "$RECEIPT" --approved-receipt "$REVIEWER_PIN" \
  --parent .cpe/stock.json --approved-parent "$v2" --out proposal
# 別途承認された版だけを設置
python3 -B -m cpe.commission activate --root .cpe \
  --candidate proposal/edition.json --approved "$APPROVED_EDITION"
export CPE_STOCK_SHA256="$APPROVED_EDITION"
```

[第3版を作った実例](../audit_repeat_e26.py)に元の判定と手順を固定した。独立評点、許可、ソースや時刻が違えば、同じ式が得られても証跡のハッシュは変わる。未登録の型、解釈器外の式、工程や容量の制約を超える提案は自動で範囲を広げない。

## 撤回、停止、切戻し

```bash
python3 -B -m cpe.commission withdraw --parent .cpe/stock.json \
  --approved-parent "$CPE_STOCK_SHA256" --reason "$REASON" \
  --out withdrawal "$RECIPE_ID"
```

この時点では提案のみ。重大な場合は従来の Plant.stop() で直ちに止める。停止解除・変更許可は設置担当の管理下に置く。審査後に withdrawal/edition.json を新しい版として activate し、承認値を更新する。影響した旧製品はG2のIDと親の連鎖から別途隔離・再評価する。外部提供済みの製品回収は自動化していない。

正規化した式と同一部分式の再投入、由来の親が撤回された子、旧版の再設置を拒否。数学的な同値表現を網羅した禁止にはならない。旧版保管は監査専用。導入途中の障害で履歴が途切れたら停止し、管理台帳と全版の整合を回復する。署名・耐改ざん台帳・管理者の強制分離は未実装。承認値、評価者、単一利用者の管理領域、配布ソースを信頼する。

標準へ戻す場合は新規受付を止め、完了記録と未確定領域を分け、別の設置領域で設定を解除する。元の注文の品質要求を満たせない経路では受理しない。全体を戻す場合は `git worktree add --detach ../cpe-return cpe-e23-v1` と当時の保管領域を組み合わせる。資産機能のみ戻す場合の基準は cpe-e25-v1.1。現役台帳を古い版で直接開かない。旧設定による失効回避は禁止。本番切替は別工程。
