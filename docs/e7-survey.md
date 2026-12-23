# CPE E7　既存実装と研究結果の調査

2026-12-23 JST · [取得元、コミット、原文ファイルの SHA-256](../records/e7/sources.json) · [E6 の観測](e6.md)

E6 では、計画を省くと速くなる一方、従来合格した顧客別集計が失敗した。修復のたびにどの版を残すか、次に何を見せるか、どこからやり直すかを別々に扱える既存実装を調べた。**小さく切り出せる箇所は Aider の完全一致置換。比較の参考になるのは DSPy の候補保持、PATSSEL の修正と再生成の組合せ、LangGraph の再開と再実行の区別**である。

以下の「実装」は固定した公開ソースの静的読解、「報告」は著者の条件での結果、「判断」は CPE への移植を考えた評価・仮説を示す。調査ではパッケージの導入・実行、外部モデル呼出、モデル・訓練データ取得をしていない。CPE の実測、実際の採用範囲、配備判断は別に扱う。

## 版と適用条件

開発版は取得時の既定ブランチ先頭。版数はソースの宣言で、公開済み配布物との一致は前提にしない。下表の 3.12 と 3.14 は各配布単位の `Requires-Python` 範囲内を○、範囲外を×、宣言未確認を？とした。全依存の解決、ネイティブ拡張の供給、動作確認は含まない。依存は主なものを抜粋した。

| 対象と固定版 | Python 条件 | 3.12 | 3.14 | ライセンス | 依存・追加条件 |
|---|---|:---:|:---:|---|---|
| [DSPy 3.5.1](https://github.com/stanfordnlp/dspy/blob/2c90703aae625a5513fa5b9ca78b4c6fe75c7d58/pyproject.toml) | `>=3.10, <3.16` | ○ | ○ | [MIT](https://github.com/stanfordnlp/dspy/blob/2c90703aae625a5513fa5b9ca78b4c6fe75c7d58/LICENSE) | Pydantic、requests、diskcache、cloudpickle、両版で GEPA |
| [PATSSEL 5e93ba84](https://github.com/AtharvKulkarni22/PATSSEL/blob/5e93ba8422fc3e523aff1a594d2ef0eed91aba9a/README.md) | 実験は 3.10.19 | ？ | ？ | [Apache-2.0](https://github.com/AtharvKulkarni22/PATSSEL/blob/5e93ba8422fc3e523aff1a594d2ef0eed91aba9a/LICENSE) | [torch 2.9.1、transformers 4.57.1、TRL、PEFT、bitsandbytes、W&B](https://github.com/AtharvKulkarni22/PATSSEL/blob/5e93ba8422fc3e523aff1a594d2ef0eed91aba9a/requirements.txt) |
| [Pydantic AI Harness](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/src/pydantic_ai_harness/pyproject.toml) + [slim](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/pydantic_ai_slim/pyproject.toml) 43d824a9 | `>=3.11` | ○ | ○ | [Harness MIT](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/src/pydantic_ai_harness/LICENSE)・[slim MIT](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/pydantic_ai_slim/LICENSE) | 版は Git から算出し対応する slim を固定。httpx2、genai-prices、slim 経由で Pydantic、pydantic-graph、OpenTelemetry API |
| [Aider v0.86.1](https://github.com/Aider-AI/aider/blob/b8b521f143f06be420e0c3ea4fe0a7fddc8db0da/pyproject.toml) b8b521f1 | `>=3.10,<3.13` | ○ | × | [Apache-2.0](https://github.com/Aider-AI/aider/blob/b8b521f143f06be420e0c3ea4fe0a7fddc8db0da/LICENSE.txt) | [LiteLLM 1.75.0、GitPython、tree-sitter、PostHog](https://github.com/Aider-AI/aider/blob/b8b521f143f06be420e0c3ea4fe0a7fddc8db0da/requirements.txt) |
| [Aider 開発版](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/pyproject.toml) 5dc9490b | `>=3.10,<3.15` | ○ | ○ | [Apache-2.0](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/LICENSE.txt) | [版は動的、基準値 0.86.3.dev](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/__init__.py)。[LiteLLM 1.82.3 ほか](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/requirements.txt) |
| [SWE-agent](https://github.com/SWE-agent/SWE-agent/blob/3ea751c087f32b16e039a2233dd6eefecef325d5/pyproject.toml) [1.1.0](https://github.com/SWE-agent/SWE-agent/blob/3ea751c087f32b16e039a2233dd6eefecef325d5/sweagent/__init__.py) | `>=3.11` | ○ | ○ | [MIT](https://github.com/SWE-agent/SWE-agent/blob/3ea751c087f32b16e039a2233dd6eefecef325d5/LICENSE) | SWE-ReX、LiteLLM、GitPython、datasets、Flask。分類子の Python 表記は 3.12 まで |
| [OpenHands SDK 1.73.1](https://github.com/OpenHands/software-agent-sdk/blob/030faaab061e94cdffc3e9bd3d501580eb1ca156/openhands-sdk/pyproject.toml) | `>=3.12` | ○ | ○ | [MIT](https://github.com/OpenHands/software-agent-sdk/blob/030faaab061e94cdffc3e9bd3d501580eb1ca156/LICENSE) | LiteLLM、FastMCP、Pydantic、lmnr。端末・編集ツールは別パッケージ |
| [LangGraph 1.3.6](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/langgraph/pyproject.toml) + [checkpoint 4.4.2](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/checkpoint/pyproject.toml) | `>=3.11` | ○ | ○ | [本体 MIT](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/langgraph/LICENSE)・[保存層 MIT](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/checkpoint/LICENSE) | langchain-core、SDK、prebuilt、xxhash、Pydantic、保存層は ormsgpack |
| [LLMCompiler a00c9d35](https://github.com/SqueezeAILab/LLMCompiler/blob/a00c9d35507507da70e8c637eee64efc8c1857ae/README.md) | 例は 3.10 | ？ | ？ | [MIT](https://github.com/SqueezeAILab/LLMCompiler/blob/a00c9d35507507da70e8c637eee64efc8c1857ae/LICENSE) | [LangChain と community 0.2.6、OpenAI 1.3.7、tiktoken 0.5.2、numexpr](https://github.com/SqueezeAILab/LLMCompiler/blob/a00c9d35507507da70e8c637eee64efc8c1857ae/requirements.txt) |
| [Apache Burr（Incubating）0.43.0](https://github.com/apache/burr/blob/ab3a8f24f21d914008db7b28ae3a8a18e4b2cb7d/pyproject.toml) | `>=3.10` | ○ | ○ | [Apache-2.0](https://github.com/apache/burr/blob/ab3a8f24f21d914008db7b28ae3a8a18e4b2cb7d/LICENSE) | 本体の必須依存は空。追加連携は別 |
| [GEPA 0.1.4](https://github.com/gepa-ai/gepa/blob/a1c0d0339aaac1b547448c3b7f0aa7eab63ecc47/pyproject.toml) | `>=3.10, <3.16` | ○ | ○ | [MIT](https://github.com/gepa-ai/gepa/blob/a1c0d0339aaac1b547448c3b7f0aa7eab63ecc47/LICENSE) | 必須依存は空。`full` は LiteLLM など。3.14 以降で MLflow Skinny、pyarrow などへ条件分岐 |

## どの候補を残し、次に何を試すか

### DSPy の BestOfN と Refine

**実装**　[BestOfN.forward](https://github.com/stanfordnlp/dspy/blob/2c90703aae625a5513fa5b9ca78b4c6fe75c7d58/dspy/predict/best_of_n.py#L36-L83) と [Refine.forward](https://github.com/stanfordnlp/dspy/blob/2c90703aae625a5513fa5b9ca78b4c6fe75c7d58/dspy/predict/refine.py#L86-L176) は `(module, N, reward_fn, threshold, fail_count=None)` を受ける。同一入力に対し毎回モジュールを複製し、LM の `rollout_id` を開始値から増やし、温度を 1.0 に指定する。ID の変更から、特定の設備での seed や出力の相違は保証できない。

| 項目 | BestOfN | Refine |
|---|---|---|
| 最良候補の保持 | `reward_fn(kwargs, pred)` が厳密に上回ったときだけ予測・報酬・履歴を更新。同点なら先着 | 同じ比較。直前の出力が悪化しても最良候補を保持 |
| 次の入力 | 元の入力で再試行。前回の修正指示は作らない | 閾値未達で試行が残ると、**直近の試行**の入出力、各段の履歴、報酬値、モジュールと報酬関数のソースなどを [OfferFeedback](https://github.com/stanfordnlp/dspy/blob/2c90703aae625a5513fa5b9ca78b4c6fe75c7d58/dspy/predict/refine.py#L14-L37) に渡す。次の各予測器へ `hint_` として注入 |
| 停止と戻り値 | 閾値以上で打切り。未達でも最良を返し、最良の履歴だけを外側の trace に追加 | 閾値が設定されていれば同様。最終試行後の助言呼出は省略 |

候補の trace は報酬関数の評価前にコピーする。全試行の記録を得るには別の記録点が要る。例外時は `idx > self.fail_count` を調べ、継続時にインスタンスの残数を減らす。試行番号と残数が混在し、例外や候補なしの `None` も考えられる。[LM](https://github.com/stanfordnlp/dspy/blob/2c90703aae625a5513fa5b9ca78b4c6fe75c7d58/dspy/clients/lm.py#L155-L205) と [キャッシュ](https://github.com/stanfordnlp/dspy/blob/2c90703aae625a5513fa5b9ca78b4c6fe75c7d58/dspy/clients/__init__.py#L64-L84) は既定で応答再利用、メモリ・ディスク保存を扱う。

**判断**　例えば閾値 1.0、試行枠 3 で報酬が 0.7、0.4 と続くと、Refine が保持するのは初回、次の助言の根拠は 2 回目になる。最良版を次回の修正元にもする方式は別条件として測る。公開検査だけで選び、独立採点器のコードや例を助言に渡さず、試行・助言・設備復旧を個別に計上する。閾値未達の最良版から提供を許す根拠は得られない。[DSPy 論文](https://arxiv.org/abs/2310.03714) は言語モデルの処理系と最適化を扱い、この固定版の 2 手法を CPE の修復条件で比較していない。

### PATSSEL の修正と再生成

**実装**　[公開された Qwen 実験](https://github.com/AtharvKulkarni22/PATSSEL/blob/5e93ba8422fc3e523aff1a594d2ef0eed91aba9a/README.md) は元コードと失敗情報から直す候補、仕様から作り直す候補を 1 件ずつ生成する。再生成は Qwen3-8B、修正は同モデルに学習済み debugger LoRA を追加。検証テスト生成は Qwen3-4B-Instruct-2507 で、RL 条件では検証用 LoRA も使う。Base／RL は検証側の区分で、Gold は参照テストで選ぶ上限比較である。

[HE+Fix の選択](https://github.com/AtharvKulkarni22/PATSSEL/blob/5e93ba8422fc3e523aff1a594d2ef0eed91aba9a/scripts/run_hefix.py#L1152-L1169) は同じ検証テストを両候補に実行する。[choose_candidate](https://github.com/AtharvKulkarni22/PATSSEL/blob/5e93ba8422fc3e523aff1a594d2ef0eed91aba9a/scripts/run_hefix.py#L620-L627) は通過数を優先し、同点で再生成だけが指定対象に通れば再生成、残りは修正。この経路の対象添字は 0。選択後の参照採点と旧版に戻す集計は分かれ、[主表作成](https://github.com/AtharvKulkarni22/PATSSEL/blob/5e93ba8422fc3e523aff1a594d2ef0eed91aba9a/scripts/make_main_table.py#L25-L40) は HE+Fix と LeetCode で `non_backtracking` を読む。候補と生成テストの実行、外部データの読込み、[訓練での W&B 記録](https://github.com/AtharvKulkarni22/PATSSEL/blob/5e93ba8422fc3e523aff1a594d2ef0eed91aba9a/scripts/train/train_test_generator.py#L510-L535) を伴う工程がある。

**報告**　[EMNLP Findings 論文の表 1 と限界](https://aclanthology.org/2026.findings-emnlp.2173.pdf#page=7) では、同じ方法を 2 回使う対照にも選択を入れた。Qwen3-8B・RL 検証時の正解率（%）を抜粋する。分母は [評価集合の参照テスト総数](https://aclanthology.org/2026.findings-emnlp.2173.pdf#page=6) で、CPE が数える全例合格の注文率とは単位が異なる。

| 候補 2 件の構成 | LeetCodeDataset | LiveCodeBench | HE+Fix |
|---|---:|---:|---:|
| 再生成 2 件 | 71.0 | 22.8 | 89.3 |
| 修正 2 件 | 63.3 | 23.9 | 92.1 |
| 修正と再生成 | 70.6 | 25.5 | 95.2 |

**判断**　検証方法と課題により順位が変わる。主実験の修復モデルは 8B 級 2 系統。CPE の小型量子化モデルと既存の公開例だけで選ぶ場合、追加の生成・検査を含めた独立良品数と総時間を測り直す必要がある。初回の通過率だけで片方を先に選ぶ設計でも、両方を作って選ぶ実験の成績は使えない。

## 編集と実行権限

### Aider の whole と diff

**実装**　v0.86.1 の [WholeFileCoder](https://github.com/Aider-AI/aider/blob/b8b521f143f06be420e0c3ea4fe0a7fddc8db0da/aider/coders/wholefile_coder.py#L10-L128) はファイル名と囲みから全行を取り出し、`apply_edits` でファイルを丸ごと書く。[EditBlockCoder](https://github.com/Aider-AI/aider/blob/b8b521f143f06be420e0c3ea4fe0a7fddc8db0da/aider/coders/editblock_coder.py#L15-L76) の `diff` は SEARCH と REPLACE の行ブロックを対にする独自形式。[解析器](https://github.com/Aider-AI/aider/blob/b8b521f143f06be420e0c3ea4fe0a7fddc8db0da/aider/coders/editblock_coder.py#L386-L537) はファイル名の補完やシェル入力の分離も行う。

* [perfect_replace](https://github.com/Aider-AI/aider/blob/b8b521f143f06be420e0c3ea4fe0a7fddc8db0da/aider/coders/editblock_coder.py#L146-L154) は改行込みの行リスト 3 個を受け、最初に一致した連続行を置換して文字列を返す。不一致は暗黙の `None`。空検索・複数一致を拒否する処理はない。関数内は組込み機能だけで完結する。
* [上位の置換処理](https://github.com/Aider-AI/aider/blob/b8b521f143f06be420e0c3ea4fe0a7fddc8db0da/aider/coders/editblock_coder.py#L127-L187) は末尾改行の追加、字下げ差、先頭空行、省略記号への対応も試す。末尾の編集距離探索は直前の `return` で到達しない。`apply_edits` は他の編集中ファイルにも一致を探す。[do_replace](https://github.com/Aider-AI/aider/blob/b8b521f143f06be420e0c3ea4fe0a7fddc8db0da/aider/coders/editblock_coder.py#L364-L384) は空検索で追記や新規ファイル作成まで行う。`dry_run` の場合もこの関数に入るので、書込み隔離は外側で必要になる。
* [解析経路](https://github.com/Aider-AI/aider/blob/b8b521f143f06be420e0c3ea4fe0a7fddc8db0da/aider/coders/editblock_coder.py#L21-L36) はシェル入力を収集する。CLI 全体では [PostHog の有効化条件](https://github.com/Aider-AI/aider/blob/b8b521f143f06be420e0c3ea4fe0a7fddc8db0da/aider/analytics.py#L76-L130) や開発版の [更新照会](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/main.py#L722-L738) も確認対象になる。

**判断**　短い関数では全文再生成の方が出力形式は単純。局所変更では置換の方が短くなる可能性があるが、検索部の再掲、照合拒否、再試行まで数える。切り出す場合は対象を固定し、親版を照合し、非空・唯一の一致を確認後にメモリ上で適用する。変更全体を元の検査に戻す。v0.86.1 と調査時の開発版で [whole](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/coders/wholefile_coder.py)、[diff](https://github.com/Aider-AI/aider/blob/5dc9490bb35f9729ef2c95d00a19ccd30c26339c/aider/coders/editblock_coder.py)、ライセンス本文の各 SHA-256 が一致した。パッケージ全体には上表の Python 版差が残る。

### Pydantic AI の Agent と Harness

**実装**　[Agent](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/pydantic_ai_slim/pydantic_ai/agent/__init__.py#L1140-L1235) は `output_type`、`tools`、`toolsets`、`capabilities` を受ける。[GraphAgentState](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/pydantic_ai_slim/pydantic_ai/_agent_graph.py#L1627-L1646) が履歴、使用量、出力再試行数、ステップ、実行・会話 ID を保持する。[RunContext](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/pydantic_ai_slim/pydantic_ai/_run_context.py#L290-L358) からツールが依存や再試行回数を参照できる。上位の [Harness](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/docs/harness/index.md) では `Agent(..., capabilities=[LocalWorkspace('.'), Coder()])` のように機能を組み、`run_sync` で実行する。

* [ModelRetry](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/pydantic_ai_slim/pydantic_ai/exceptions.py#L95-L111) をツールや出力検証から送出するとモデルに再考を促す。`retries` はツールと出力で別枠、既定は各 1。テキストの出力検証は実行内で共有し、出力ツールでは個別の既定になる。通信再試行は別に管理する。
* [Coder の実装](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/src/pydantic_ai_harness/pydantic_ai_harness/coder/_capability.py#L65-L111) はファイル操作に連続 5 回の再試行枠を置く。規定の条件で枠を使い切ると、失敗を `ToolFailed` でモデルに知らせ方針変更を許す。[UsageLimits](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/pydantic_ai_slim/pydantic_ai/usage.py#L560-L598) のリクエスト数（既定 50）とツール呼出数（既定は上限なし）は別に設定できる。
* [Coder の権限](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/src/pydantic_ai_harness/pydantic_ai_harness/coder/_capability.py#L280-L316) はファイル操作、シェル、委譲を含む。ローカルのシェルは作業ディレクトリ外にも届き、実行終了後まで動き得る。[計測](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/pydantic_ai_slim/pydantic_ai/_telemetry.py) では span 内容の記録条件と送信先を点検する。

**判断**　構造検査と限定した関数呼出には Agent の一部で足りる。Coder 一式を接続すると、上限、権限、履歴が CPE と二重になる。ローカル推論の明示、使用可能な操作の限定、独立 QA と提供権限の分離、総消費の一元管理が導入の検討点となる。

### リポジトリ全体を扱う二つの実装

* **SWE-agent**　[DefaultAgent.step / run](https://github.com/SWE-agent/SWE-agent/blob/3ea751c087f32b16e039a2233dd6eefecef325d5/sweagent/agent/agents.py#L1235-L1294) が観測・行動を反復し、[RetryAgent](https://github.com/SWE-agent/SWE-agent/blob/3ea751c087f32b16e039a2233dd6eefecef325d5/sweagent/agent/agents.py#L385-L441) は試行の軌跡保存・選択も行う。[SWEEnv](https://github.com/SWE-agent/SWE-agent/blob/3ea751c087f32b16e039a2233dd6eefecef325d5/sweagent/environment/swe_env.py) は SWE-ReX でコマンドを実行する。既定構成に Docker を使い、[モデル接続](https://github.com/SWE-agent/SWE-agent/blob/3ea751c087f32b16e039a2233dd6eefecef325d5/sweagent/agent/models.py) と保存履歴の扱いを決める必要がある。[研究](https://arxiv.org/abs/2405.15793) の対象は SWE-bench と HumanEvalFix。環境に対する複数操作の設計には参考になる。単一関数の再生成には環境構築・権限管理が増える。
* **OpenHands Software Agent SDK**　[Agent](https://github.com/OpenHands/software-agent-sdk/blob/030faaab061e94cdffc3e9bd3d501580eb1ca156/openhands-sdk/openhands/sdk/agent/agent.py#L540) を受け取る [Conversation](https://github.com/OpenHands/software-agent-sdk/blob/030faaab061e94cdffc3e9bd3d501580eb1ca156/openhands-sdk/openhands/sdk/conversation/conversation.py#L34-L89) がローカル・リモートの実行を取り持ち、[send_message、run、set_confirmation_policy](https://github.com/OpenHands/software-agent-sdk/blob/030faaab061e94cdffc3e9bd3d501580eb1ca156/openhands-sdk/openhands/sdk/conversation/base.py#L231-L298) が操作の入口。別配布の [FileEditorTool](https://github.com/OpenHands/software-agent-sdk/blob/030faaab061e94cdffc3e9bd3d501580eb1ca156/openhands-tools/openhands/tools/file_editor/definition.py#L193) と [TerminalTool](https://github.com/OpenHands/software-agent-sdk/blob/030faaab061e94cdffc3e9bd3d501580eb1ca156/openhands-tools/openhands/tools/terminal/definition.py#L268) がある。[LocalWorkspace](https://github.com/OpenHands/software-agent-sdk/blob/030faaab061e94cdffc3e9bd3d501580eb1ca156/openhands-sdk/openhands/sdk/workspace/local.py#L17-L48) はホストを直接操作し、環境設定に応じて完了通知も送る。[Laminar](https://github.com/OpenHands/software-agent-sdk/blob/030faaab061e94cdffc3e9bd3d501580eb1ca156/openhands-sdk/openhands/sdk/observability/laminar.py#L30-L57) の有効化設定にも注意する。[SDK 論文](https://arxiv.org/abs/2511.03690) の実験は SWE-Bench Verified と GAIA。対話・承認・遠隔実行まで必要な業務では利点があるが、CPE 内の小規模比較では実行区画と状態の対応付けが増える。

## 依存、停止、再開

### LangGraph の StateGraph

**実装**　[StateGraph](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/langgraph/langgraph/graph/state.py#L135-L160) は共有状態の一部をノードが更新し、必要に応じてキーごとの reducer が値を統合する。`add_node`、[add_edge と add_conditional_edges](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/langgraph/langgraph/graph/state.py#L932-L1000) で接続する。`add_edge([a, b], c)` は両方の終了を待つ。[compile(checkpointer=...)](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/langgraph/langgraph/graph/state.py#L1181-L1210) 後のグラフを `invoke` などで動かす。保存機構とキャッシュの引数は独立している。

| 場面 | 固定版の挙動 | CPE で追加確認するもの |
|---|---|---|
| 状態を保存 | [保存層](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/checkpoint/langgraph/checkpoint/base/__init__.py#L148-L232) は `thread_id` を軸に状態とメタデータ、親設定、`pending_writes` を区別する。チェックポイントは実行ステップの境界に置く | 要求版、契約、成果物と実際の保存先、確定済み費用 |
| 並行した片方が失敗 | 成功したタスクが同一ステップ内で残した書込みが `pending_writes` にあれば、[通常の再開](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/langgraph/langgraph/pregel/_loop.py#L870-L902) で復元できる。未完了側は再実行やエラー処理に回す | 親の合格、入力・検査器の版、二重実行・二重計上の防止 |
| 明示的な過去からの再実行 | [時間を戻す操作、またはスレッドが既に通過した保存点への再開](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/langgraph/langgraph/pregel/_loop.py#L997-L1028) では完了済みも再実行する。最新点への再開は ID を指定しても成功分を戻し得る | 再実行時の新しい試行識別子、残予算、再度起き得る外部副作用 |

[上流テスト](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/langgraph/tests/test_pregel.py#L936-L1035) の例では初期値 1 に成功側が 2 を加え、相方が落ちる。最新状態の読み出しでは 3、保存点 ID を指定した読み出しでは 1。再開後に相方が 3 を返し、成功側 1 回のまま 6 になる。これはテストに書かれた期待値である。

**判断**　再開できる状態があっても、注文変更後の成果物の有効性、検査合格や提供許可は個別に照合する。[保存先](https://docs.langchain.com/oss/python/langgraph/persistence) がメモリ内ならプロセス終了で失われる。永続化する場合は検査入力やモデル履歴の保管範囲を定め、[RemoteGraph の接続先と LangSmith 追跡設定](https://github.com/langchain-ai/langgraph/blob/2d0dc8c66c5b11e74e58dbe7fa01a09b28158d26/libs/langgraph/langgraph/pregel/remote.py) をローカル実行から切り離す。

### LLMCompiler の役割分担

**実装と対応案**　[原論文](https://arxiv.org/abs/2312.04511) の 3 役と実装の関係を表にした。右列は CPE に置く場合の案である。

| 役割 | 公開実装 | CPE の対応 |
|---|---|---|
| Planner | [plan / aplan](https://github.com/SqueezeAILab/LLMCompiler/blob/a00c9d35507507da70e8c637eee64efc8c1857ae/src/llm_compiler/planner.py#L190-L282) が計画をまとめて、または順次生成。[出力解析](https://github.com/SqueezeAILab/LLMCompiler/blob/a00c9d35507507da70e8c637eee64efc8c1857ae/src/llm_compiler/output_parser.py#L97-L137) が道具と参照からタスク・依存を構成 | L3 が案を工程と契約に変換し、承認可能な範囲を検査 |
| Task Fetching Unit | [TaskFetchingUnit](https://github.com/SqueezeAILab/LLMCompiler/blob/a00c9d35507507da70e8c637eee64efc8c1857ae/src/llm_compiler/task_fetching_unit.py#L82-L165) が依存完了を調べ、引数の参照を実値に差し替え、実行可能なものを非同期起動 | L2 が準備済みの工程を選び、親版と残予算を再確認 |
| Executor | [Task の呼出](https://github.com/SqueezeAILab/LLMCompiler/blob/a00c9d35507507da70e8c637eee64efc8c1857ae/src/llm_compiler/task_fetching_unit.py#L42-L57) と同ユニット内の `_run_task` がツールを実行し観測を格納 | L1 が操作を制限し、L0 が計算。合否・提供の判断は別に保持 |

[LLMCompiler._acall](https://github.com/SqueezeAILab/LLMCompiler/blob/a00c9d35507507da70e8c637eee64efc8c1857ae/src/llm_compiler/llm_compiler.py#L234-L304) は観測をまとめ、`join` による回答か再計画へ進む。[公開例](https://github.com/SqueezeAILab/LLMCompiler/blob/a00c9d35507507da70e8c637eee64efc8c1857ae/README.md) は HotpotQA、Movie Recommendation、ParallelQA。モデル API、[Wikipedia 検索](https://github.com/SqueezeAILab/LLMCompiler/blob/a00c9d35507507da70e8c637eee64efc8c1857ae/src/docstore/wikipedia.py)、ログの入出力がある。

**判断**　複数の道具を同時に使える場合の待ち時間短縮は、1 スロットで推論する工程にはそのまま当てはまらない。計画確定前の先行実行では、不採用の案に費やした時間、取消せない副作用、親の差替えによる無効化も扱う必要がある。

### 軽量な状態管理と実験外での最適化

* **Apache Burr**　[`@action(reads=..., writes=...)`](https://github.com/apache/burr/blob/ab3a8f24f21d914008db7b28ae3a8a18e4b2cb7d/burr/core/action.py#L2040-L2100) と [ApplicationBuilder](https://github.com/apache/burr/blob/ab3a8f24f21d914008db7b28ae3a8a18e4b2cb7d/burr/core/application.py#L2282-L2624) の `with_actions`、`with_transitions`、`with_state_persister`、`initialize_from` で状態遷移と保存・復帰を構成する。[この版の telemetry](https://github.com/apache/burr/blob/ab3a8f24f21d914008db7b28ae3a8a18e4b2cb7d/burr/telemetry.py#L18-L47) は無効化済みの互換用関数。明示した tracker、フックや保存先は別に点検する。工程が読み書きする状態と分岐を見える形にできるが、現行台帳と同期する設計が必要になる。
* **GEPA**　[optimize](https://github.com/gepa-ai/gepa/blob/a1c0d0339aaac1b547448c3b7f0aa7eab63ecc47/src/gepa/api.py#L53-L96) は文章部品の初期値、訓練・検証集合、評価器や [adapter](https://github.com/gepa-ai/gepa/blob/a1c0d0339aaac1b547448c3b7f0aa7eab63ecc47/src/gepa/core/adapter.py)、振り返り用モデル、評価回数上限などを受け取る。既定の候補選択は Pareto。追跡に使える W&B と MLflow のフラグは既定で偽。[保存先の再利用](https://github.com/gepa-ai/gepa/blob/a1c0d0339aaac1b547448c3b7f0aa7eab63ecc47/src/gepa/api.py#L182-L201) や振り返りモデルへの履歴入力には注意が要る。[原論文](https://arxiv.org/abs/2507.19457) の狙いは反復評価によるプロンプト改善。既知注文だけを用いた次版の探索に適し、未使用注文の独立受入との混用は成績を汚す。

## 出典の検算と再配布

[取得記録](../records/e7/sources.json) は対象 10 件、Aider の追加タグを含む 11 版。動的版は `dynamic`、版や Python 範囲の宣言を確認していないものは `null`。再取得時は `ref` の移動に備え、`repository` から `commit` を取得し、`git show <commit>:<path>` の生バイトを SHA-256 で照合する。記録は参照した主なファイルの同一性を確かめるためのもので、依存閉包の監査や配布物の署名検証は行っていない。

* [MIT](https://opensource.org/license/mit) のコードを複製・再配布するときは対象の著作権表示と許諾文を保持する。Pydantic AI Harness には別途 [第三者表示](https://github.com/pydantic/pydantic-ai/blob/43d824a953c8adb574fcebf475fc17ff8e75875a/src/pydantic_ai_harness/THIRD_PARTY_NOTICES.md)、DSPy のモデル情報にも [個別表示](https://github.com/stanfordnlp/dspy/blob/2c90703aae625a5513fa5b9ca78b4c6fe75c7d58/dspy/clients/model_metadata/LICENSE) がある。
* [Apache-2.0 第 4 条](https://www.apache.org/licenses/LICENSE-2.0) に従い、再配布時はライセンス全文、変更ファイルへの変更表示、該当する権利・帰属表示を保持する。配布元の NOTICE がある場合は関連する帰属表示も引き継ぐ。Aider の両版と PATSSEL のツリーに NOTICE は見当たらなかった。Burr には [NOTICE](https://github.com/apache/burr/blob/ab3a8f24f21d914008db7b28ae3a8a18e4b2cb7d/NOTICE) と [wheel 向け](https://github.com/apache/burr/blob/ab3a8f24f21d914008db7b28ae3a8a18e4b2cb7d/LICENSE-wheel)・[ソース配布向け](https://github.com/apache/burr/blob/ab3a8f24f21d914008db7b28ae3a8a18e4b2cb7d/LICENSE-sdist) の文書がある。
* 依存ライブラリ、モデル、追加学習済み重み、データセット、評価問題の利用・配布条件は別に確認する。ソースのライセンスだけでこれらの再配布可否は判断できない。
