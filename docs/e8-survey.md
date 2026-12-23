# E8　候補を増やすとき、何を選び、何を伝えるか

2026-12-23 JST · [E7のソース調査と許諾一覧](e7-survey.md) · [調査した版とファイル](../records/e7/sources.json) · [E7の生産結果](e7.md) · [E8の探索規則](e8-protocol.md)

E7で既正解17項目を全部残した候補は、誤答7項目もそのまま残した。別の既知課題では置換に成功しても変更前後のコードが同じだった。**候補の多様性、選択能力、次の試行に渡す情報、最終合格を別々に観測する**必要がある。今回は複数候補の生成と評価を制御できるDSPy BestOfNをL1の第一候補にした。併せて小型モデルに与える作業文脈を検討した。

以下の数値は出典にある著者の報告。CPEの実測値は別記する。原実装の試験、論文のベンチマーク、現在のソースは版や条件が異なる。根拠を確認できなかった比較は未確認とした。機能の不選定は今回の設備・課題に限る。

## 1　小型モデル向けの仮説

[Try Again, Don’t Look Back の方法と表1](https://arxiv.org/pdf/2607.26117#page=2) は、Qwen2.5-Coder-Instruct 1.5B、3B、7B の Q4_K_M、6 GB GPU 1台で、MBPP+ 378題を評価した。初回を貪欲復号に固定し、不合格時は温度0.8で最大8回追加する。各条件の共通初版から、直前の失敗をどう伝えるかを変更した。次は3Bの結果。

| 再試行の文脈 | 途中で一度でも参照検査に通った割合 | 出力トークン概数 |
|---|---:|---:|
| 元の指示だけ | 77.8% | 76千 |
| 失敗版と失敗通知 | 70.9% | 89千 |
| 失敗版、失敗入力、期待値、実値 | 73.5% | 84千 |
| 上記に文章による原因分析を追加 | 74.3% | 284千 |

[同論文の比較](https://arxiv.org/pdf/2607.26117#page=3)で、3Bの失敗版＋通知は元の指示だけより6.9ポイント低く、通知を詳しい診断に変えた差は有意と報告されていない。合格時点で停止するため、許容試行数が同じでも消費量は異なる。このプレプリントのモデルはコード専用版で、試行数、検査の見え方、成功の定義もCPEと違う。診断だけを与え失敗版を外す条件は上表にない。

**CPEの仮説**　前案の再掲が固着を招くなら、公開検査結果で候補を評価しつつ、生成器には失敗版を読ませずに再抽選する余地がある。原仕様だけ、診断を追加、前案まで追加、の順に比較すれば、診断と前案の効果を分離できる。温度と試行上限はそれぞれ別の要因になる。[今回の探索](e8-protocol.md)では3回目を、元の指示だけで再抽選する sample と、選出案に検査情報を加えて修復する guide に分ける。後者は選択・前案・診断・再提出防止の組合せとして評価する。全体の合格率、初版失敗からの救済率、同一コード再提出率、項目の解消・退行・欠測と消費時間を併記する。コードが変わっただけでは改善に数えない。

## 2　L1 品質改善Loop

### DSPy BestOfN と Refine

[公式APIの例](https://dspy.ai/current/api/modules/BestOfN/) は GPT-4o mini、ChainOfThought、首都を尋ねる入力、単語数を判定する報酬、N=3、閾値1。単語数が合う誤答も通る例で、報酬が要求をどれだけ表すかが重要になる。公式例と[上流の試験](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/tests/predict/test_best_of_n.py)から、この2方式を小型モデルでコード修復に使った性能差は確認できない。上流試験の最初のケースは模擬応答で、長さ1文字を検査して3回呼び、同点の先頭を返す。名称だけで初回合格の動作確認と解釈しない。

**版の確認**　[固定した配布物と実行境界](e8-dependency.md)を参照。[PyPIの3.5.1 wheel](https://pypi.org/project/dspy/3.5.1/#files) と [タグ3.5.1](https://github.com/stanfordnlp/dspy/tree/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3)を独立に照合した。比較対象をPythonファイルだけに絞ると、270個のうち269個がバイト一致し、差は `dspy/__metadata__.py` の版文字列1行だった。許諾文3件も一致。E7で読んだ開発版と今回のwheelでは BestOfN と Refine のソースが一致した。

| 処理 | [BestOfN.forward](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/predict/best_of_n.py#L36-L83) | [Refine.forward](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/predict/refine.py#L87-L176) |
|---|---|---|
| 生成 | 各回モジュールを複製し、LMの写しを設定。元の入力を使う | 同じ複製手順。助言があると各予測器の入力に hint_ を追加 |
| 評価と保持 | reward_fn に入力と予測を渡す。厳密に高い報酬だけで最良予測と履歴を更新 | 同じ。次の助言を作る材料は直近の試行 |
| 未達時 | 残り回数があれば次の抽選へ | 残り回数があれば OfferFeedback で各段の改善案を生成 |
| 終了 | 閾値以上で終了。全試行未達でも最良予測を返し得る | 閾値を指定した場合に同じ。最終回の後の助言は省略 |
| 費用 | 単発の生成器と決定的報酬なら最大N推論とN検査 | 各生成と各助言が1推論で済めば最大2N−1推論とN検査。形式再試行は別途要計上 |

[現行の公式解説](https://dspy.ai/current/diving-deeper/built-in-module-variants/)と固定ソースでは、各試行に温度1.0を指定し、rollout_idを加算する。[旧解説](https://dspy.ai/3.0.0/tutorials/output_refinement/best-of-n-and-refine/)には毎回違う温度と読める説明がある。IDの相違はキャッシュの識別に使え、ローカル推論の乱数系列は設備側でも確認する。設定を探索する場合はDSPyが要求した温度、実設備へ渡した温度、seedを区別する。

**接続時の検証点**

1. 生成器用の[モジュールの複製](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/primitives/base_module.py#L112-L148)時に、注文の残量、設備接続や権限をコピーしない。各回の評価、全試行の入出力とコストをCPEに残す。DSPyの外側へ残るのは最良候補のtraceだけで、報酬評価前に採取される。
2. 両方式とも内部で例外を捕捉して継続し得る。fail_count はインスタンス上で減り、0を渡すと初期化時にNになる。失敗を試行許可に読み替えないため、工程単位で生成し、停止・例外・判定不能の後に新規操作を拒否する。Tenacityとの二重反復は不要。
3. 閾値1を公開全件合格だけに割り当てると、同じ試行列なら最初の全件合格で停止する。閾値未達の最良版を持つだけで出荷数は変化しない。保持の寄与を主張するには、最終版と最良版の差、実際に次の修復元が変わったか、そこから合格したかを追う。報酬の最大値と独立QAを別に扱う。
4. [依存宣言](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/pyproject.toml)でPythonは3.10以上3.16未満。3.12と3.14ではGEPAも入る。依存導入により自動最適化を許可しない。ローカル接続に不要なクラウド連携を省き、[メモリ・ディスクキャッシュ](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/clients/__init__.py#L22-L84)と履歴保存先を管理する。

**選定判断**　BestOfNには再抽選、候補評価、勝者保持、早期終了が揃う。Refineでは報酬関数とモジュールのソース、入出力、予測器の履歴、報酬を助言器へ渡す。複数段の責任箇所を絞る場合に価値がある一方、1関数、4096トークンの文脈、残り1試行という条件では、検査に基づく再生成に使える枠を助言が消費する。追加推論なしで比較できる方を優先した。Refineの助言能力について性能評価は保留する。

### PATSSEL

[論文の表1～3](https://aclanthology.org/2026.findings-emnlp.2173.pdf#page=7)では、修正1件と再生成1件を作り、共通の検証テストで選ぶ。対照は修正2件または再生成2件を同じ選択器に渡す。Qwen3-8Bの再生成、RL訓練した修正器、Qwen3-4B-Instruct-2507系のRL検証器の条件で、混合方式の参照テスト通過率はHE+Fixで95.2%、修正2件で92.1%。LeetCodeDatasetでは混合70.6%、再生成2件71.0%と逆転した。後者400件の混合方式では参照テストによる選択と70件で不一致、うち48件で検証テストの識別力に問題があった。候補の質と選択器の質には別の対照が必要になる。

[公開実装](https://github.com/AtharvKulkarni22/PATSSEL/blob/5e93ba8422fc3e523aff1a594d2ef0eed91aba9a/scripts/run_hefix.py#L620-L628)は通過数、指定テストでの差、修正優先の順で選択する。同スクリプトの生成設定は最大1024、温度0.7、top_p 0.8を初期値に持つ。論文全条件の設定とは区別する。残り1試行で両候補を作る余裕はない。2案を用意できても、追加の学習済み重み、検証テスト生成・隔離、検証器の適格性評価が必要になる。公開例だけで選ぶ構成に原論文の利得を移せないため導入を留保した。

## 3　L1 Harness

### Aider

[著者の形式比較](https://aider.chat/docs/benchmarks.html)はExercismのPython 133題、GPT-3.5とGPT-4、最大2回。初版失敗時は先頭50行までの検査エラーを与えた。GPT-3.5では全文提示が安定し、GPT-4ではwholeとdiffの成績が近くdiffに費用・待ち時間の利点があった。初期世代のモデルでの結果で、現在のAider全体を評価したものではない。

v0.86.1の[全文形式](https://github.com/Aider-AI/aider/blob/b8b521f143f06be420e0c3ea4fe0a7fddc8db0da/aider/coders/wholefile_coder.py)はファイル名と囲みから内容を抽出し、[編集形式](https://github.com/Aider-AI/aider/blob/b8b521f143f06be420e0c3ea4fe0a7fddc8db0da/aider/coders/editblock_coder.py)は照合・字下げ補正や他ファイルの探索も行う。短い関数では検索行の再掲と編集構文の費用も含める。3Bでは署名固定と本文の全文出力、検査情報の量を優先して検討する。ファイル横断操作、Git、シェル、計測送信の管理とPython 3.14適合を要する一式の導入は見送る。E7の単関数の結果では上流Harnessの効果は判定できない。

### Pydantic AI

[公式のCoder例](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/docs/harness/index.md#L34-L63)はAnthropic向けの設定、LocalWorkspace、ファイル操作・検索・シェル・委譲を組み合わせる。構造検証向けには Agent の output_type、output validator、[ModelRetryと再試行予算](https://pydantic.dev/docs/ai/core-concepts/retries/)で不備をモデルに通知できる。ツールの失敗、出力の失敗、通信異常で上限の適用箇所が異なる。今回調べた資料には同じ3Bでの制御有無の比較を見いだせなかった。単一のPython関数では、構造適合後の論理不一致を外部テストで評価する必要が残る。複数形式の契約を扱う段階で、検証からの差し戻しだけをXRIで計上できるかを先に検証する。

### SWE-agent

[原論文の表3](https://arxiv.org/pdf/2405.15793#page=6)はSWE-bench Lite 300件、GPT-4 Turbo、1件4ドルの予算。編集にlintを組み合わせた解決率は18.0%、lintなし15.0%、編集機能なし10.3%。直近5観測を残す条件18.0%に対し全履歴15.0%だった。長い履歴を扱う場合には[LastNObservations](https://github.com/SWE-agent/SWE-agent/blob/3ea751c087f32b16e039a2233dd6eefecef325d5/sweagent/agent/history_processors.py#L85-L135)で残す数、更新間隔、保持・除外タグを設定できる。CPEの3試行では直近5件制限が作動しない可能性が高い。SWE-ReX環境や外部コマンドを追加する前に、1回の観測に何を残すかを調べる。

### OpenHands SDK

[SDK論文の表3～4](https://arxiv.org/pdf/2511.03690#page=13)はSWE-Bench Verifiedの433会話・39870イベントを再生し、ローカル永続化の1イベント中央値0.20ミリ秒、状態再生4.1ミリ秒を報告した。Claude Sonnet 4で旧版と新版の解決率はともに68%。Sonnet 4.5の64.6%から72.8%への差には拡張思考への対応も含まれ、履歴機構だけには帰属できない。[Conversation.run](https://github.com/OpenHands/software-agent-sdk/blob/030faaab061e94cdffc3e9bd3d501580eb1ca156/openhands-sdk/openhands/sdk/conversation/base.py#L242-L271)は試行上限・停滞時に、ローカルでは状態値を残し、遠隔では例外を返す。再開を主題にする際は会話ID、上限、確認方針とG3の版を対応付ける。今回の小規模比較への導入では、イベントの重複保存と追加の操作権限管理が生じる。

## 4　L3設計・L2実行とIMP

| 対象 | 公開根拠と設定 | CPEで効果を判別できる条件・留保理由 |
|---|---|---|
| LangGraph | [固定版の上流試験](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/langgraph/tests/test_pregel.py#L936-L1035)では分岐後に一方を失敗させ、最新状態からの再開で成功済みの書込みを利用する。StateGraph、checkpointer、thread_id、条件辺が鍵。[メモリ保存](https://docs.langchain.com/oss/python/langgraph/persistence)は再起動で失われる。 | 成功枝を残す中断、最新状態からの再開、過去版からの再実行を分け、二重操作、再計上、陳腐化を調べる。検査済み親の版と残量を再確認する保存層が必要。通常の直列生成では差を測れない。 |
| LLMCompiler | [論文表C.1と付録D](https://arxiv.org/pdf/2312.04511#page=15)ではPlannerの出力を完成前から道具へ順次配信すると、GPT-4 Turboを用いたParallelQAで21.72秒から16.69秒、GPT-3.5 TurboのHotpotQAで4.00秒から3.95秒。計画中に依存解決済みの道具を実行して待ちを隠す。[TaskFetchingUnit](https://github.com/SqueezeAILab/LLMCompiler/blob/a00c9d35507507da70e8c637eee64efc8c1857ae/src/llm_compiler/task_fetching_unit.py#L82-L165)が準備済み作業を起動する。 | 推論と同時に使える独立した長時間の道具と承認済みの作業範囲が必要。1推論スロットで計画と生成を重ねられず、未承認工程の先行実行も許可できない。 |
| Apache Burr | [状態保存の公式例](https://burr.apache.org/docs/concepts/state-persistence/)では各アクション後に保存し、[initialize_from](https://github.com/apache/burr/blob/ab3a8f24f21d914008db7b28ae3a8a18e4b2cb7d/burr/core/application.py#L2553-L2597)で resume_at_next_action、開始点、保存先を指定する。 | 分岐や長い中断を含む業務で最後に確定した状態からの再開と全再実行を比較する。毎回の永続化費用、失敗状態の扱い、G3との同期が増える。 |
| NetworkX 3.7 | [topological_generations](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.dag.topological_generations.html)で最早実行可能世代を、[descendants](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.dag.descendants.html)で変更点から到達できる後続を得る。変更点自身は別途含める。 | [E7](e7-graph-plugin.md)では実行順が固定。共通親の変更時に旧・新版の影響集合と無関係な枝を区別する実験に適する。版やQA証跡の有効性は呼出側で照合する。 |
| GEPA | [論文表3](https://arxiv.org/pdf/2507.19457#page=10)はQwen3 8B、HotpotQA、IFBench、Hover、PUPAで進化手順を揃え、集約得点が最良1候補を更新する方式54.89、BeamSearch 53.95、課題別Pareto選択61.28。[設定](https://github.com/gepa-ai/gepa/blob/a1c0d0339aaac1b547448c3b7f0aa7eab63ecc47/src/gepa/api.py#L53-L96)は候補選択方式、反省モデル、ミニバッチ、評価回数上限。 | 多数の訓練・選抜事例と反省・再評価の費用が必要。今回の少数の設定案は直接比較する。将来IMPで使う場合も探索集合と最終受入を分け、提案の承認と運用設定の変更は別工程とする。 |

LangGraph、Burr、NetworkXについて上記の検証対象はモデルを必要としない状態・依存の性質である。確認した公式資料からは、3Bの単一スロットで各機能を有効・無効にした独立良品数の比較は得られなかった。障害注入での再開成功と自然発生した欠陥の修復を個別に評価する。
