# E8　DSPyの配布物と実行境界

[候補調査](e8-survey.md) · [E7のプラグイン契約](e7-plugins.md)

本稿は上流ソースと配布物の静的調査、および設置時に確認する条件を扱う。機構の寄与、CPEで使用した経路、性能と採否は実測記録で判定する。

## 対象版の特定

| 対象 | 内容 |
|---|---|
| 配布物 | [DSPy 3.5.1 の PyPI 公開ファイル](https://pypi.org/project/dspy/3.5.1/#files)　`dspy-3.5.1-py3-none-any.whl`、Python 3.10以上3.16未満 |
| wheel の SHA-256 | `09eb855b864042640dd79483d5aad621ce6c156b79a8d44b2c3f5a43a233b514` |
| 上流 | [タグ3.5.1の参照先](https://github.com/stanfordnlp/dspy/tree/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3)　`d1cc394a546c2d55ebb9a6f28e8f1703591d25e3` |
| [BestOfN のソース](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/predict/best_of_n.py) の SHA-256 | `d228b6bd67fb5b1b67869ba39a714cb04362bd117707509d16860bb8ff3694e4` |

2026-12-23 に PyPI の公開ハッシュを照合し、wheel の `dspy/` 以下278ファイルを上流コミットの同じパスと比較した。277件はバイト一致。差は [`__metadata__.py`](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/__metadata__.py) の版表示1行で、タグ側が3.5.0、配布側が3.5.1。E7で読んだ開発ブランチ先頭とは一部のファイルが異なるため、再現には上表のwheelを用いる。PyPIの当該版には配布物の来歴証明が付いていない。ハッシュとソースの比較で確認した範囲に限定する。

## 機構・制約と設置時の確認

| 上流の動作 | CPEで確認すべき境界 |
|---|---|
| [BestOfN.forward](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/predict/best_of_n.py#L50-L83) は候補ごとにモデル設定とモジュールを複製する。温度を1.0に指定し、rollout IDを増やす。報酬が上回る場合のみ更新し、閾値到達で停止する。 | 注文全体で設備・計量器・停止状態を共有する。rollout ID、実際にL0へ渡したseedと温度、実際の候補数を区別する。温度を制限する場合は適合化として記載する。 |
| [リクエスト構成](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/clients/requests.py#L36-L64) では rollout ID は実行制御用である。[実行器](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/clients/execution.py#L94-L131) は文字列から生成設定を含む要求を構成する。直接 Request を渡すと明示した config が使われる。 | LMの設定値だけで実設備の多様化を推定しない。試行別の設備実績と照合する。 |
| 最良候補のトレースだけが外側の trace に追加される。報酬関数はそのコピーの後で実行される。次回に前案や検査理由を自動供給する処理はない。 | 全試行の候補、欠陥、評価と選択をCPEで保存する。フィードバックの追加や最良版からの再生成は別の処理と明記する。最良候補が不合格なら出荷できない。 |
| [BestOfNの例外処理](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/predict/best_of_n.py#L75-L83) は通常例外を捕捉し、内容を出力して次の候補へ進み得る。失敗回数の内部値も減らす。 | 注文ごとに状態を作る。停止、判定不能、期限切れを内部で吸収させない。異常時は次の設備利用を拒否し、返却された旧候補でも合格にしない。例外文字列を公開ログに保存しない。 |
| [3.5の接続手順](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/docs/docs/community/normalized-lm-api-migration.md#L350-L392) は同期の `complete(Request) → Response` を許容する。[BaseLM](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/clients/base_lm.py#L85-L136) の既定は応答キャッシュ有効、設備呼出の追加再試行3回。[実行器](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/clients/execution.py#L487-L516) は候補展開も担当する。 | 個々のLM要求は1候補、`cache=False`、`num_retries=0`。BestOfNの候補数とLM側の生成数を掛け合わせない。通信の復旧、期限、回数、資源上限の監督はXRI・GOVへ残す。 |

[接続アダプタ](../cpe/generative/rollouts.py) は `dspy.Module` のモデル受渡しを明示し、同期エンジンに許可した推論を渡す。上流の試行IDと候補番号、呼出と採点の順序、最終選択をCPEでも照合する。設備・検査側の例外を上流の候補失敗処理から分離し、呼出元で元のHaltを再送出し、その他の例外はHaltに変換する。DSPyが指定した温度と設置側で適合化した実温度は区別する。資源の実績は設備側の台帳を参照する。

## 通信・記録・実行権限

* **モデル情報の通信**　[公式移行資料](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/docs/docs/community/normalized-lm-api-migration.md#L79-L86) と [読込処理](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/clients/model_metadata/__init__.py#L43-L88) で、必要時に料金・能力表を外部から取得する経路を確認した。LiteLLM本体の利用有無にかかわらず、プロセス起動前に `LITELLM_LOCAL_MODEL_COST_MAP=True` を設定し、`LITELLM_MODEL_COST_MAP_URL` を継承しない。`1` はこの版の判定を満たさない。独自エンジンで料金プロバイダが未指定なら[価格推定は不明](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/clients/costs.py#L35-L50)となる。実績はローカル設備のトークン数と実時間から取る。
* **テレメトリ**　[LiteLLM連携部](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/clients/_litellm.py#L12-L34) はロード時に同ライブラリのテレメトリを無効化する。BestOfNの反復自体に外部トラッカーへの送信は見当たらなかった。別途設定できる[コールバック](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/dsp/utils/settings.py#L15-L40)や[GEPAのW&B連携](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/teleprompt/gepa/gepa.py#L420-L431)は使わない。外部サービスの鍵、プロキシ、観測エージェントを持ち込まず、外向き通信を遮断できる研究環境を用いる。静的確認だけで依存全体の無通信を保証できない。
* **記録**　[応答キャッシュ](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/clients/__init__.py#L22-L87) は既定でディスクとメモリを使う。[LMのcache=False](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/clients/execution.py#L255-L272) は当該要求の応答キャッシュ読書きを停止する。追加のモジュールを使う際は専用プロセスで `dspy.configure_cache(enable_disk_cache=False, enable_memory_cache=False)` とし、`DSPY_CACHEDIR` を専用の一時領域に向ける。[履歴保存](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/clients/base_lm.py#L19-L31) では履歴上限を0にしてもグローバル履歴が残り得る。注文単位の `dspy.context` に `disable_history=True`、空の trace と callbacks を渡す。台帳は注文ごとにCPEで封印する。
* **コードと状態**　未信頼の設定・モデル・保存状態を復元しない。[外部クラスの復元](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/clients/base_lm.py#L255-L303) や [PythonInterpreter](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/primitives/python_interpreter.py) は候補選択に不要。シェル、モデル指定のファイル名・URL、メディア、ツール呼出を許可しない。生成物はCPEの隔離検査器に限って実行する。信頼済みライブラリは同じPythonプロセスの権限を持つため、設置側で許可した版のみを読み込む。

## ライセンス・保守負担

DSPyとその依存を合わせて、対象のLinux x86-64環境ごとに25パッケージ。共通wheelが20件、CPython 3.12／3.14別が各5件で、計30ファイルの配布メタデータと許諾ファイルの存在を照合した。実物のSHA-256を集計し、[依存固定表](../requirements-e8.txt)の30ハッシュと集合が一致した。ABI別は charset-normalizer、pydantic-core、PyYAML、regex、rpds-py。配布物の合計は3.12側が7,725,011バイト、3.14側が7,701,066バイト。E7の任意依存は別扱い。

| wheelの許諾表示 | パッケージと版 |
|---|---|
| MIT | dspy 3.5.1、annotated-types 0.8.0、anyio 4.16.0、attrs 26.1.0、cachetools 8.0.5、charset-normalizer 3.5.3、gepa 0.1.4、json-repair 0.64.10、jsonschema 4.26.0、jsonschema-specifications 2025.9.1、pydantic 2.14.4、pydantic-core 2.50.5、PyYAML 6.0.5、referencing 0.37.0、rpds-py 2026.9.1、typing-inspection 0.4.5、urllib3 2.8.1 |
| BSD-3-Clause | cloudpickle 3.1.3、idna 3.22 |
| Apache-2.0 | diskcache 5.6.4、requests 2.34.2 |
| Apache-2.0 AND CNRI-Python | regex 2026.12.19 |
| MPL-2.0 | certifi 2026.11.20 |
| MPL-2.0 AND MIT | tqdm 4.70.2 |
| PSF-2.0 | typing-extensions 4.16.0 |

DSPy本体の許諾文は [MIT](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/LICENSE) で原本と一致した。wheelには [同梱lm15](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/_vendor/lm15-LICENSE) と [モデル情報](https://github.com/stanfordnlp/dspy/blob/d1cc394a546c2d55ebb9a6f28e8f1703591d25e3/dspy/clients/model_metadata/LICENSE) の許諾文もある。今回、配布物を公開正本に同梱しない。将来の再配布時は著作権表示と許諾文を保持し、同梱物の個別条項を確認する。特に [MPL対象ファイルの配布](https://www.mozilla.org/en-US/MPL/2.0/FAQ/#distribute-my-binaries) では対応ソースの提供方法を確認する。上表は各配布物の宣言を集計したもので、内包する全資材の個別審査は対象外。

更新するときは、同じパッケージ版でも各ABIの配布物を照合する。モデル情報の読込先、例外時の挙動、複製後の温度と計量器、未採用候補の記録、停止後の再呼出禁止を再確認し、保存応答の再生と新しい実機比較を分ける。
