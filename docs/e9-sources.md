# E9　生成設備の選定根拠と配布物

2026-12-23 JST · [試験条件](e9-plan.md) · [L0接続](../cpe/generative/llama.py)

## 過去の生産結果から立てた仮説

[E4](e4.md) は早期停止で良品数を変えずに時間が短くなった。[E6](e6.md) では計画省略で新たに通る注文と従来の合格を失う注文の両方があった。[E7](e7.md) の新規4件は全方式未完遂。[E8](e8.md) の選択器は良い途中案を保持できたが、確認4件の標準方式では43.615秒のうち推論が42.946秒を占め、選択器を足しても初回不合格を救済できなかった。

そこで、同じ労力で最初の案の正答範囲を広げれば、追加生成の費用も抑えられると考えた。設備変更で1回の推論が遅くなる可能性もある。既存3Bと、同じCPU・エンジンで使える4Bの2配布物を候補にし、[既存課題での選抜](e9-plan.md)では制御とサンプリングを固定する。4B間の差は配布物単位で判定する。3Bと4Bでは学習内容、規模、モデル世代が同時に変わる。

## 原著・公開実装とCPEでの適用条件

* [Qwen2.5技術報告](https://arxiv.org/abs/2412.15115) は指示学習や構造化データへの対応を説明する。[Qwen3技術報告](https://arxiv.org/abs/2505.09388) は大小モデル間の知識移転や思考切替を扱う。今回の [4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/README.md) は非思考専用。公式の LiveCodeBench v6 は旧Qwen3-4B非思考26.4に対して35.1。3Bや今回の量子化版の比較は含まれず、CPEでの改善幅は実測が必要になる。
* 同カードの推奨は温度0.7、top_p 0.8、top_k 20、min_p 0。既定対照は温度0.35、top_p 0.9、top_k 40、repeat_penalty 1.04。min_p を省略すると [b7100の既定](https://github.com/ggml-org/llama.cpp/blob/b7100/common/common.h#L145) は0.05。推奨構成の検証には0の明示が必要になる。[配布元の対話テンプレート](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/tokenizer_config.json) は assistant の開始位置を定義し、CPEでは続けて署名を与える。API上のツール自動実行は使わない。
* [llama.cpp b7100](https://github.com/ggml-org/llama.cpp/releases/tag/b7100) の [対応アーキテクチャ](https://github.com/ggml-org/llama.cpp/blob/b7100/src/llama-arch.cpp#L33) と [サーバーの入力再利用](https://github.com/ggml-org/llama.cpp/blob/b7100/tools/server/README.md#L507) を確認した。処理するバッチによって生成が変わり得るため、既存の cache_prompt 無効を維持する。起動・モデル切替、推論、検査、失敗を含む注文時間を分け、常駐時の成績を注文ごとの起動へ無条件に適用しない。
* [FrugalGPT](https://arxiv.org/abs/2305.05176) は回答を評価しながら複数設備を順次利用する。[RouteLLM](https://arxiv.org/abs/2406.18665) は選好データ等を使って振り分けを学習する。外部API料金の節約をCPU単一スロットの時間短縮へ換算できない。まず固定設備で測り、複数設備の運転には追加の起動時間、常駐メモリ、残りの推論枠、振り分け誤りを含めた検証が必要になる。

## 照合結果と利用条件

各配布版の公開ファイル情報のSHA-256・バイト数と既存GGUFの実測が一致した。4Bは取得時のリビジョン記録も一致した。追加のモデル取得は行っていない。

| 設置キー / 公開版 | バイト | SHA-256 |
|---|---:|---|
| [legacy · Qwen2.5-3B-Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/blob/7dabda4d13d513e3e842b20f0d435c732f172cbe/qwen2.5-3b-instruct-q4_k_m.gguf) | 2104932768 | `626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d` |
| [q4km · Unsloth Qwen3-4B-Instruct-2507 Q4_K_M](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/blob/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf) | 2497281120 | `3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597` |
| [q40 · Unsloth Qwen3-4B-Instruct-2507 Q4_0](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/blob/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_0.gguf) | 2375773280 | `e0ba675d86ab277c61701c6793659b2ae801d95e3be791464c321e6fbf613be2` |

GGUFのテンソル型を [ggmlの型定義](https://github.com/ggml-org/llama.cpp/blob/b7100/ggml/include/ggml.h) と照合した。4Bは各398テンソル。q4km は F32 が145、Q4_K が216、Q6_K が37。q40 は F32 が145、Q4_0 が248、Q4_1 が4、Q6_K が1。[層ごとの型選択](https://github.com/ggml-org/llama.cpp/blob/b7100/src/llama-quant.cpp#L358-L379) にも見られるように、名称上の4ビットでも内訳が異なる。ファイルサイズだけから実行時メモリや速度の順位は決められない。

[3Bのライセンス](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/blob/7dabda4d13d513e3e842b20f0d435c732f172cbe/LICENSE) は研究・評価を対象とする Qwen Research License で商用利用には別途許諾が必要。[4B原版](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/LICENSE) と [Unsloth版](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/tree/a06e946bb6b655725eafa393f4a9745d460374c9) は Apache-2.0 表示。[llama.cpp](https://github.com/ggml-org/llama.cpp/blob/b7100/LICENSE) は MIT。[既存サーバーの照合値](e4-service.md) を継承する。正本には重みや実行バイナリを含めない。再配布の際は配布対象ごとに許諾文、表示、同梱資材の条件を再確認する。
