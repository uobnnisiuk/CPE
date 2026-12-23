# E23 設置、確認、交換と切戻し

[採用範囲](e23.md) ／ [設計対応表](design.md) ／ [記録再生](../records/e23/README.md)

## 制御の分担

```mermaid
flowchart TD
    owner[発注側] -->|要求・公開例・照会可能な入力| inquiry[L3 要求具体化]
    inquiry -->|確認する引数を1件提示| owner
    owner -->|質問の指紋と承認した期待値| bind[L3 照合と契約確定]
    bind --> g1[(G1)]
    g1 --> plan[L3 方法選定・設計審査]
    plan --> g2[(G2 承認版)]
    g2 --> sup[L2 依存制御・変更監督]
    sup --> work[L1 組立・検査]
    work -->|失敗の観測| sup
    sup -->|E21 変更要求| plan
    work --> g3[(G3 由来と成果物)]
    g3 --> qa[独立QA]
    qa --> permit[証拠・品質ゲート・出荷許可]
    permit --> owner
    l4[L4 目的・予算] --> plan
    gov[GOV 停止・権限] --> permit
    gov --> sup
    inquiry --> xri[XRI]
    plan --> xri
    work --> xri
    qa --> xri
    xri --> devices[L0 推論・探索・コンパイラ・隔離検査]
    sup --> imp[IMP 生産外の比較と採否]
```

図は論理的な受渡しの要約。照会前の需要は発注側の原版。確認後にだけ新しいG1を作る。G2は承認した演算定義、実行順、使用設備、検査、親版を保持。G3は実際の代入文の指紋、由来、依存先と製品を保持する。GOVは各設備予約と確定時にも停止・入力変更を検査する。IMPが権限や常用構成を自動変更することはない。

- [照会](../cpe/generative/clarify.py) は同一課題の公開例と発注側が許可した入力だけを使用する。[仮説生成器](../cpe/generative/hypotheses.py)で初期の例と未回答の入力をまとめて観測する。期待値の照合は既知例だけ。未回答部分の予測の組合せで候補を区別し、同じ予測の式には一票だけを与える。探索幅、深さ、最大提案数と同点時の順序はE22を維持した。
- 照会先は許可した入力集合のうち項目ごとの不一致ペア比率の合計が最大のもの。同点は先頭。実装のヒストグラム計算とは別に監査では全ペアを列挙する。発注者には引数と指紋だけを提示する。未回答入力を正解扱いしない。
- 確認後は実測した版の処理を踏襲する。説明可能な候補が揃えば `menu`、不足なら `clean` を設置側が許可した範囲で選ぶ。公開例に基づく候補再探索とLLMによる仕様解釈は別動作。推論開始後に別方式へ予算を追加しない。E21の事後再設計を使うには、別途 `q40/replan` を選ぶ。二つの方式の効果を足し合わせていない。
- [設備・計量](../cpe/generative/equipment.py)、[許可と出荷](../cpe/generative/runtime.py)、[再検証](../cpe/generative/verify.py)は共通。プラグインIDを発注者に指定させない。発注者応答の真偽判断と業務上の入力範囲の保証は、信頼された発注者と設置者の責務。

## 操作例

Linux x86-64、libseccomp、Python 3.12または3.14。[既存のモデルと推論サーバー](e9-service.md)を使い、E9_Q40 と E4_SERVER に検証済みのローカルファイルを指定する。既設エンドポイント、外部API、追加のPython依存は不要。発注UIを直接変更しない。新たな作業場所で起動し、既存の `.cpe` とは分離する。

```sh
export PYTHONPATH="$PWD"
src="$PWD/examples/e23/route.json"
pool="$PWD/examples/e23/route-pool.json"
reply="$PWD/records/e23/check/answer.json"
cd "$(mktemp -d)"
python3 -B -m cpe.clarified ask example "$src" "$pool"
python3 -B -m cpe.clarified produce example "$src" "$pool" --reply "$reply"
python3 -B -m cpe.clarified verify example "$src" "$pool" --reply "$reply"
```

[実行例の回答](../records/e23/check/answer.json)はこの注文の確認専用。一般の発注では次のように取り扱う。

1. [発注例](../examples/e23/route.json) の外部関数と同じ情報契約、[候補](../examples/e23/route-pool.json)と同じ引数配列のリストを用意する。候補は重複なし1〜32件。列は整数32個まで、整数引数は追加1個まで、絶対値1000以内。返却値は3〜4項目の整数辞書。初期契約に公開例1件以上、追記後も20件以下かつ既存の発注サイズ内。仕様で許可された入力だけを提示する。
2. `ask` の状態は `NeedsConfirmation`。発注者は提示された `args` に対する全項目の正しい値を回答する。回答ファイルの `question` は発行された指紋、`answer` はその引数と `expected` 辞書。署名・本人確認は別途必要。回答のない状態を合格にしない。
3. [ワーカー](../cpe/clarified.py)は原版と質問を再照合し、別の契約を `.cpe/orders` に確定する。照会と確定を含む計算時間を100秒の枠から差し引き、回答待ちと設備起動は除く。追加QAが必要な設置では適合する承認済みの CPE_QA_CONTRACT を絶対パスで設定する。注文やLLMに検査内容を選ばせない。
4. `Delivered` のみ `.cpe/runs/<id>/delivery.zip` が提供対象。外部受入で不合格になったものは使用しない。再検証では照会、回答後の契約、採用した方式、設備とソース、製品と判定の対応を確認する。停止や拒否、異常中断後は未確定物を引き継がず、新しいIDで開始する。

## 保守

変更範囲を限定するには、仮説の観測は hypotheses.search、照会規則は clarify.issue、式の型とコード生成は dataflow、版変更は synthesis、再構成監査は witness を交換する。新しい演算では探索とコード生成の両方の意味を確認し、隔離検査・外部採点と比較する。実装、依存と設定を固定して未使用課題で再評価する。旧台帳の監査には当時のコードを使う。

停止は従来どおり同一工場の `Plant.stop()`、再開は原因解消と停止確認後の `Plant.resume()`。本番への配備・自動切替は含まない。試験を外す場合は専用ワーカーを終了し、従来のサービス設定を使う。E19に戻すには別領域で `git worktree add --detach ../cpe19 cpe-e19-v1`。E21の再設計だけが必要なら同様に `cpe-e21-v1` を指定する。過去の承認や検査結果を新しい版への許可に使わない。
