# E8　候補生成と評価の交換契約

[原図と設計裁定](design.md) · [E7の交換境界](e7-plugins.md) · [配布物照合](e8-dependency.md) · [実験と採否](e8.md) · [設置方法](e8-service.md)

## 当初構成図との対応

既存の generation/v1 の optimizer スロットを利用。実装は方式B。DSPy本体に変更は加えない。設置側が選択を省略した注文は従来の3スロットのまま通る。

| 論理構成要素 | E8で担当する判断・状態 | 境界 |
|---|---|---|
| L4、GOV | 要求、上限、設置側の選択を固定。停止と確定を監督 | [runtime.submit](../cpe/generative/runtime.py) は利用者指定のモジュール名や温度を受け取らない |
| L3 | 外部APIと公開例を確認し、単工程とQAを独立承認 | [planning](../cpe/generative/planning.py) の既存経路。設計推論0回。内部試行を工程として増やさない |
| L2 | 承認順の呼出、合格工程、上申と失敗の管理 | [workflow.supervise](../cpe/generative/workflow.py)。新方式は親工程のない生成1件に限定 |
| L1 Harness | bound-v2 で署名と生成範囲を拘束。公開情報から選出案の修復文脈を作る | 同じ context と extract を使う。guide の追加情報は [portfolio.revision](../cpe/generative/portfolio.py) に限定 |
| L1 Agent Loop | 一度に工程内の候補1件と許可された test 操作だけを実行 | work の attempt。モデルによるツール指定、ファイル操作、承認は不可 |
| L1 品質改善Loop | BestOfN が候補を順番に要求、採点し、最高点を保持。guide は選出後に残枠1回で修復可能 | [rollouts.best](../cpe/generative/rollouts.py)、Episode、portfolio。E7の trials と重ねない |
| Recovery Loop、XRI、L0 | 設備障害、残資源、期限、実測、推論を管理 | [Meter](../cpe/generative/equipment.py) が唯一の計量器。[Local](../cpe/generative/llama.py) は既定0.35と承認済み温度だけを使用 |
| 横断QA、出荷 | 全公開例を独立プロセスで再検査。証跡の保存、合格、許可、提供を分ける | QA、authorize、[verify](../cpe/generative/verify.py)。実験用の非公開採点は提供後に別途実施 |
| DB | G1の要求・入力版、G2の承認記録、G3の由来・製品と試行記録を照合 | [history](../cpe/generative/history.py) は文脈、温度、候補、評価、選出から工程合格までを再計算 |
| IMP | 既知課題で設定を比較し、凍結した新規課題で採否を判定 | 研究用スクリプトのみ。稼働中の設定や検査を自動変更しない |

## 入出力と状態

1. 設置側は [Selection](../cpe/generative/plugins.py) の optimizer を `sample` または `guide` にする。単工程の interface 注文、whole、bound-v2、E5観測、試行枠3が必要。G2にID、build 1、依存版、実装ハッシュ、温度列、候補数、閾値、許可を保存。PluginSet と突合する。追加推論枠は0。注文や生成物にプラグイン選択権はない。
2. BestOfN は注文内で新規生成する。入力は1つの作業指示と生成・検査への限定したコールバック。DSPyがLMとモジュールを複製しても、生成先は同じ注文の計量器である。各回の rollout ID、作業指示、ツール不在、温度要求1.0を確認する。初期実験は1.0をそのまま使用。調整構成は設置側の列 0.35、0.8、0.35 を段階別に適用する。実温度は Inference.message、初期設定は設備profileに残る。応答キャッシュ、SDK側再試行、追加の批評呼出は使わない。
3. L1 は生成前に残枠と停止を照合。組込み経路では署名復元、隔離検査、Assessment の後で当該応答と検査結果を関連付ける。reward は同一応答の検査結果を読み、再検査は発生しない。単独測定では reward 内で隔離検査を1回行う。どちらも各候補1検査。判定不能は中止する。
4. 報酬は全検査合格だけ1。未観測項目は加点しない。同点は先行案を保持する。選出結果は1始まりの winner、順序付き rewards、候補コード版 output として Selection に記録。独立生成は前の失敗を文脈から外す。guide は2案とも不合格の場合だけ、選出したコードと診断の版を Repair に束縛する。安定した項目、各キーの最初の反例、1件の検査指摘を与え、関数本体を再生成する。3案目が上回ったときだけ更新する。
5. 最終候補を FinalChoice に記録。過去の同一案は Assessment.decision.identical に記録する。CPEが報酬列、選出順、全件合格と候補版を再照合してから StageAccepted を確定。全案未達は L2 に上申し Exhausted。部分点だけでG3、合格証跡や出荷許可は発行しない。G3は製品の版と成功した設備呼出を参照し、失敗の履歴は全件を台帳に残す。

標準の停滞判定は従来どおり。sample と guide では許可した候補選択が次の行動を決める。標準の判断と二重に再試行しない。台帳の repairs は組込み時の追加試行を数える。独立再生成と指摘付き修復を比較するには [results_e8](../results_e8.py) の samples と feedback を使う。

## 異常と保守

上流が通常例外を置換または捕捉する経路で、停止理由を失うことが障害注入で分かった。設備利用と報酬評価の中止を局所的な Abort で上流ループの外へ伝え、元の Halt を復元する。他の異常は失敗として閉じる。プラグイン不在、版違い、オフライン設定不備、契約外用途の自動代替はない。既存の停止照合は工程境界と設備期限で働く。外部ライブラリを権限隔離の境界には使わない。

交換時には次の単位を別々に扱う。

* 候補の出し方と選択を変える場合は rollouts.best の `(prompt, temperatures, generate, inspect) → (zero_based_winner, scores)` に対応させる。各番号で生成と評価は必ず1対1。順位規則を変える場合は履歴の再計算も新しい版に合わせる。
* 業務固有の診断と文脈は portfolio の score、revision に置く。公開例が辞書でない別業務では評価器の情報契約から定め直す。依存の変更はロック、配布物、許諾、読み込み元、通信、例外経路を両Python版で再確認する。
* 既存IDを別設定に流用しない。REGISTRY と manifest、ready、適用範囲、履歴検査を更新し、停止・不適合・予算・独立QA・改変の[試験](../tests/test_dspy_e8.py)を行う。旧台帳は生成元の固定版で照合する。新設定は既知課題の調整後、別の未使用課題で再評価する。

本版で保存した2設定は研究用。単一スロットの小型モデルで候補を比較する試験に使用できる。複数工程、別の編集プラグインとの併用、課金型モデル、自動選択、運用への一律適用は評価対象外。
