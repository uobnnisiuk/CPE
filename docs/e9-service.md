# E9　実装境界・設置・追試・切戻し

[原設計との対応](design.md) · [設備の根拠とライセンス](e9-sources.md) · [採否条件](e9-plan.md) · [追加試験](e9-recast.md) · [研究結果](e9.md)

## 設置側で一つの組合せを固定する

Linux x86-64、libseccomp.so.2、POSIXロック、信頼されたPythonとローカルCPUを使用する。実機試験はCPython 3.12.3。標準構成とE9の試験構成は外部Pythonパッケージ不要。E7・E8の任意構成まで再生する場合は[E8の固定配布物と環境変数](e8-service.md)も準備する。モデルや実行バイナリは正本に含めない。

* [E4の設置手順](e4-service.md)に従って b7100 の llama-server を E4_SERVER に設定する。E4_MODEL は従来の Qwen2.5-3B。E9_MODEL は Qwen3-4B-Instruct-2507 Q4_K_M、E9_Q40 は同 Q4_0 の絶対パス。起動する設置設定に対応する1ファイルのみ必要。ハッシュは[選定資料](e9-sources.md)と [llama.py](../cpe/generative/llama.py)を参照する。
* 信頼できる設置側が専用ワーカーの環境変数 CPE_GENERATIVE_LINE を設定する。未設定または default はE8標準。その他は `legacy`、`q4km`、`q40`、`q40-long` のいずれかと `whole`、`compact`、`recast` のいずれかをスラッシュで結ぶ。未知値、指紋不一致、未設置、不適合で代替機を自動選択しない。登録済みの全組合せで性能を確認したわけではない。
* 推奨は小規模な注文の `q40/whole`。実験限定の `q40-long` は E9_Q40 と同じ重みを使う別の設備ID。L1の各生成だけ70秒・780トークンまで、従来は40秒・520。注文全体100秒、総出力1800などの予算は同じで、残り時間・残量・文脈の最小値で制限する。復旧で予約分を戻さない。操業例で不成立のため常用しない。
* 明示した構成は生成注文の **interface 単工程** 専用。旧 functions、既存の決定的業務、E7・E8の研究方式は従来のワーカーを維持する。発注者から設備、パス、プラグイン名、試行権限を受け取らない。発注UI、自然文と添付の対応、方針、履歴、製品名を変更しない。
* 自分で起動した一時サーバーのみを利用し終了する。外向き通信を禁止した専用作業領域に置く。同じ台帳への同時書き込みやモデルの実行中交換は行わない。

実機で1件試す例。あらかじめ E4_SERVER と E9_Q40 を設定し、未使用ディレクトリから起動する。新しい実行ごとに未使用IDを使う。

```sh
set -eu
src=$PWD
work=$(mktemp -d)
export PYTHONPATH="$src"
export CPE_GENERATIVE_LINE=q40/whole
(
  cd "$work"
  python3 -B -m cpe.generative submit trial --attachment "$src/examples/e9/final/east.json"
  python3 -B -m cpe.generative verify trial --attachment "$src/examples/e9/final/east.json"
)
```

Delivered の場合のみ製品が提供される。verify は封印、ソース版、許可された機器構成、生成・検査・許可の対応と公開再検査を照合する。実機の再推論は行わない。追加の非公開判定とは区別する。

## 機能の配置と変更範囲

| 原設計 | 実装と契約 |
|---|---|
| L4・GOV | [入口](../cpe/generative/__main__.py)は設置側の選択を固定。受注時の添付指紋を照合。停止・権限・締切・出荷条件は従来どおり |
| L3・L2 | [runtime](../cpe/generative/runtime.py)で要求に適合した工程と設備を確認。新Harnessは親なしの単工程に限定。既存の工程設計・独立承認・監督を使う |
| L1 | [plugins](../cpe/generative/plugins.py) と [workflow](../cpe/generative/workflow.py) に既存のスロットを利用。whole は従来どおり。compact は全例を引数列と返却値の対に変換して署名を拘束。recast は初回がE5の revise 対象のときだけ、前案を外して同じ要求を再提示。進展判定と打切りはE5。設備障害の復旧はXRI |
| L0・XRI | 設置キーから事前登録した機器ID、重み指紋、モデルパスの環境変数を決定。共通のChatML、サーバー、生成設定、計量器、1スロットを使用。モデルAPIを上位へ持ち込まない |
| DB | L4目的情報に完全な設備プロファイル。G1に要求、入力、受入、目的情報の版。G2に機器一覧、プラグイン、工程、ゲート。G3に呼出由来と製品版。イベントに各実行、試行、停止、検査の対応 |
| QA・出荷 | [history](../cpe/generative/history.py)は実行時の文脈を再構成。[verify](../cpe/generative/verify.py)はプロファイル全体を許可リストに照合する。生成結果の部分点は採否に使わない。隔離検査、証跡、合格、許可、提供の順を維持 |
| IMP | [results_e9](../results_e9.py)で全件の時間、課金上限として予約したトークン、独立成績を比較。設置を自動変更しない |

設備追加時は STATIONS に独立した識別子・入力元・指紋を追加する。テンプレートや推論設定が異なる設備は、新しいプロファイル、プロンプト再構成と設備照合の試験が必要。検査用の疑似応答、旧台帳の再生、実機比較を区別する。Harnessを変える場合は registry と適用契約、実行、履歴再計算の3か所を同期し、許可なしの組合せと履歴改変を試験する。

## 追試

全履歴・タグがある信頼済みの作業コピーを使う。監査では固定コミットのソースを一時復元し、全試行を保存応答で再生する。公開コピーだけで非公開例の再採点はできない。

```sh
python3 -B -m unittest discover -s tests
python3 -B audit_e9.py
```

実機再測定の順序を示す。計測時の版は選抜が 8d28355、調整と本比較が a952668、追加試験が b786f16。各版の計測には個別作業コピーを使い、対応する line_e9.py を起動する。追試で応答、時間、順位が変わった場合は別の実験として保管する。

```sh
work=$(mktemp -d)
python3 -B line_e9.py "$work/screen-q4km" q4km whole known
python3 -B line_e9.py "$work/screen-q40" q40 whole known
python3 -B line_e9.py "$work/fit-q40" q40 compact known
python3 -B line_e9.py "$work/fit-legacy" legacy compact known
python3 -B line_e9.py "$work/standard" legacy whole new
python3 -B line_e9.py "$work/candidate" q40 whole new
python3 -B line_e9.py "$work/recast" q40 recast known
```

上記は採用過程で実測した組合せを再測定する例。設置側の認可を通して CPE を駆動する。非公開の正解や採点ディレクトリを推論ワーカーへ渡さない。実験をやり直して選抜を再実施する場合は既知群を段階ごとに封印し、別環境で採点してから後続を決める。未使用集合は全群封印後に採点する。

```sh
for k in screen-q4km screen-q40 fit-q40 fit-legacy recast; do
  python3 -I -B grade_e7.py "$work/$k/runs" "$E7_HELD" "$work/$k/grade.json"
done
for k in standard candidate; do
  python3 -I -B grade_e9.py "$work/$k/runs" "$E9_HELD" "$work/$k/grade.json"
done
python3 -B results_e9.py "$work" --select
python3 -B results_e9.py "$work"
python3 -B audit_e9.py --held "$E7_HELD" "$E9_HELD"
```

最後の監査は正本の試験一式を再検証する。保管者のみ、各検査ディレクトリの親に固定した grading.json を置く。利用者資料を含む操業試験は公開アーカイブから除外する。

## 配備判断と切戻し

実運用への配備は行っていない。研究用の別領域で許諾、メモリ、レイテンシ、独立検査、停止手順を確認し、適用条件の合う注文だけを送る。停止中や未確定の台帳を新しい機器で継続しない。

既定へは新規受付を止め、処理済み・未確定領域を分けた後、専用ワーカーの CPE_GENERATIVE_LINE を解除し、E4_MODEL と新規作業領域を選ぶ。版全体を戻す場合は `git worktree add --detach "$work/e8" cpe-e8-v1` で別に展開して[E8の監査手順](e8-service.md)で確認する。旧実行の照合は当時の入力と生成版で実施する。本番E6の変更は不要。

## 旧版との回帰

E7・E8の任意ライブラリも用意した環境で、次の検査を実施した。作業用の新規ディレクトリと保管者が持つ旧入力を使う。実機測定時の作業コピーと分離する。

```sh
set -eu
work=$(mktemp -d)
sh e3_reproduce.sh "$work/regression" "$D01_INPUT" HEAD
python3 -I -B verify_worker_e5.py
python3 -B replay_e4.py
python3 -B replay_e5.py
python3 -B audit_e6.py
python3 -B previous_e8.py
python3 -B previous_e9.py
git worktree add --detach "$work/rollback" cpe-e8-v1
(
  cd "$work/rollback"
  python3 -B audit_e8.py
  python3 -B -m unittest discover -s tests
)
```

E8の最終封印は当時のソースを含むため、完全一致はE8側で検査する。previous_e9.py はE9側でE8の生成指令、候補選択、検査履歴と出荷を照合する。いずれも既存の作業領域や本番プロセスを変更せずに実施できる。
