# 文書生産と改善の運転手順

[研究報告](e30.md) ／ [記録](../records/e30/README.md) ／ [文書発注](e27.md) ／ [従来の設備と原本管理](e26-service.md)

## 環境と再検証

Linux、Python 3.12 または 3.14。履歴と全タグのある信頼した作業コピーで実行する。新規コードは標準ライブラリと既存のCPEを使用する。新しい外部サービス、クラウド照会、追加依存はない。モデル本体・実行バイナリ・実操業原票・判定表はGitに入れない。

```sh
set -eu
for e in 27 28 29 30; do python3 -B audit_papers.py "$e"; done
python3 -B learn_papers.py 28
python3 -B learn_papers.py 29
python3 -B calibrate_papers.py
python3 -B compare_papers.py
```

公開再演は固定コミット、保存した応答、出荷前の審査観測を用い、注文と審査の結合、原文、書式、G1・G2・G3、工程番号、全イベント、消費単位、審査と出荷の結合、製品バイトを検査する。観測済みの審査を再生する箇所は監査専用の一時名前空間であり、操業用の判定機構から呼べない。公開情報だけでは個々の意味判定、検査原本からの再学習、実測時間を再現できない。信頼の起点は保存したGit版と設置者の承認値であり、ハッシュだけでは署名を代替しない。

承認された採点担当は各試験の原本のパスを QA27 から QA30 として次も実施できる。読み出すのは合成資料の秘密の審査範囲。外部採点は出荷前と別の読取・照合実装を使うが同じ事前判定に依存する。停止操作やファイル交換を伴う一般の故障記録を再現する手順ではない。

```sh
python3 -B audit_papers.py 27 --held "$QA27"
python3 -B audit_papers.py 28 --held "$QA28"
python3 -B audit_papers.py 29 --held "$QA29"
python3 -B audit_papers.py 30 --held "$QA30"
python3 -B learn_papers.py 28 --held "$QA27"
python3 -B learn_papers.py 29 --held "$QA27" "$QA28"
python3 -B calibrate_papers.py --held "$QA27" "$QA28" "$QA29"
python3 -B verify_learning.py "$QA27" "$QA28" "$QA29"
python3 -B confirm_papers.py 30 "$QA30"
```

## 設置と生産

実推論は従来のローカル設備。E9_Q40 に Qwen3-4B-Instruct-2507 Q4_0、E4_SERVER に llama.cpp b7100 の専用バイナリのファイルパスを設定。版は cpe/generative/llama.py の q40 と各台帳の objective.json で照合する。CPU4スレッド、1スロット、温度0.35、top_k 40、top_p 0.9、繰返し抑制1.04、seed 71。100秒、推論6回、合計10,000トークン、出力1,800、検査10回、文脈4,096。実際の文書読解は一括1要求、最大144出力。設備障害の復旧も同じ予算。既存サービスのURLを指定したり変更する必要はない。

[例](../examples/e30/staff.json)に沿って、request、title、sections、sources を持つJSONを作る。問いは1〜6、資料は問い以上16以下。s1 から順に採番。pairs を使う場合は4問と2組の題。発注側は運転方式、判定表のパス、承認値を指定できない。設置側は別途、判定表に発注キーから各問の許容ID配列への対応を準備する。[E27の手順](e27.md)で原資料と審査条件の結合を承認する。設置者が読み取れる隔離領域に限定し、モデルにはファイル操作を許さない。

例として、次は審査担当の採点表がある場合の動作確認。新しい専用ルートで実施する。再実行には別の実行IDまたはルートを使う。

```sh
mkdir -m 700 "$NEW_ROOT"
p=records/e29/learning/policy.json
v=6b7a8be4bdeafe3026543eb363bdeb1b24bff4b747ca8dbe062b50200f0914d8
pin=6b55184a8fcd2a4762c11df663efcc6518b6c49b54c87cbba70b260949b8312f
approval=$(awk '$1=="staff"{print $2}' examples/e30/approvals.txt)
for action in submit verify; do
 python3 -B -m cpe.documents "$action" staff examples/e30/staff.json --root "$NEW_ROOT" \
   --mode revised --policy "$p" --expected-policy "$v" \
   --review-file "$QA30" --review-pin "$pin" --review-key staff --expected-review "$approval" \
   --expected-order 87c9d60119af20c4bf224646e5275c4015d8f66d109e63940e73a71469b3613a
done
```

提供対象は承認済みの版、Delivered、検証合格を満たす runs/実行ID/delivery.zip のみ。verify の計時は応答の再生時間。外部提供許可を新たに発行しない。異常終了時の .pending や candidate.zip は隔離する。運転停止は既存の Plant.stop を使用。既に始まった推論は戻り時または期限で遮断される。旧版と別ルートを使い、実行中に規則を差し替えない。審査原本は審査時にダイジェストを照合し、業務計画とモデルには答えを渡さない。

再測定する場合は bench_papers.py の引数を順に段階、方式、下記版、新しい出力先、承認済み判定表とする。全方式の終了後、各出力先に対し `python3 -I -B grade_papers.py 30 "$OUT/runs" "$QA30" "$pin" "$OUT/grade.json"` の形で事後採点する。保存先を上書きせず新規の研究記録とする。

|段階|実行順|計測版|
|---|---|---|
|E27|index reader|65cefb9aea4433141c3358edb3e93b964db93cbf|
|E28|index reader adaptive|76f419ad682fcefb34d56fd357e4b6ab741f6e54|
|E29|index reader adaptive revised|e563a468d111c1d57e1c05f2c869d2483840448f|
|E30|index reader revised selected|be1adf08b04ba84f8a1d6edc56105bbb91e10612|

## 新しい操業から学ぶ

設置側が許可した研究枠で同じ注文を index と reader で別々に実行し、停止や検査障害のない同じ実装版の封印台帳を用意する。合否は問わない。比較の追加稼働は通常の受注とは別に予算を確保する。IMPは実機を起動しない。新しい資料群でも使えるよう、段階番号と固定発注名に依存しない [設置用入口](../cpe/learn_documents.py) を用意した。

各要素が次の形のJSON配列を5〜100件、私有の研究領域に置く。パスは目録の位置を基準とする。seal は対象の manifest.json のSHA-256。目録には任意のパスが含まれるため、信頼する設置者が内容・アクセス先を確認して全体のSHA-256を別経路で承認する。未信頼の発注を渡してはならない。

```json
{
  "attachment": "order.json",
  "review": "assessment.json",
  "pin": "<審査原本のSHA-256>",
  "key": "case1",
  "index": {"path": "search/runs/run1", "seal": "<検索台帳のSHA-256>"},
  "reader": {"path": "reading/runs/run2", "seal": "<読解台帳のSHA-256>"}
}
```

`python3 -B -m cpe.learn_documents "$BATCH" "$APPROVED_BATCH" "$UNUSED_DIR"` で全件の再演と独立検査、同じ本文集合の重複排除、注文単位の除外評価、候補生成を実施する。最後に proposal.json が確定したものだけが検証対象。出力は **Proposal** であり、設置や上位権限の変更は行えない。条件に含む表記断片も含め外部に公開しない。

新しい資料で比較する前に評価条件を固定し、通常の独立QA、予算、不合格込みの良品速度で選ぶ。全出典版を再確認し、設置者が許可した場合のみ --mode selected と候補規則・別送の承認ハッシュを渡す。過去の許可を新しい製品に継承しない。元の判定・設備・処理契約が変更された場合は規則を停止し、再収集する。上流資料の撤回は運用者による利用許可の撤回が必要で、遠隔の自動失効通知はない。

## 配備と復帰

今回は隔離した研究用CLIの範囲。発注UI、本番サービス、既存推論環境の設定変更は行っていない。画面経由の受付や多利用者の認可は別の配備工程。方式の切戻しは新規注文で --mode reader を指定し、規則の2引数を外す。旧システムは別の空の領域で cpe-e26-v1 に固定し [当時の運転手順](e26-service.md) を使う。旧計測の検証には当時の固定版を使う。台帳の再封印や過去のタグの移動は不要。
