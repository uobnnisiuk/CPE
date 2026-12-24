# E50　未使用3注文の実測

[条件](../../docs/e50-protocol.md) ／ [判断](../../docs/e50.md) ／ [運転・切戻し](../../docs/workspace.md)

[通常](agent.zip)・[上限拡張](room.zip)・[自由探索](wide.zip)・[監督付き](supervised.zip)の作業記録。注文内の runs/job/events.jsonl は操作、入力、応答、観測と時間、g3.json は候補、実験や反復、停止時点。すべて審査対象の研究記録で提供品なし。

[検査と出荷判定](results.json) ／ [集計と対応比較](comparison.json) ／ [改変・停止試験](challenges.json) ／ [Python 3.12](python312.txt) ／ [3.14](python314.txt)

cpe-e50-v1 を展開して確認する。

```sh
python3 -B studio_evidence.py check examples/e50 records/e50
python3 -B study_freedom.py records/e50 | diff - records/e50/comparison.json
python3 -B challenge_workspace.py | diff - records/e50/challenges.json
python3 -B -m unittest discover -s tests
```

request_prefix は先頭から連続して一致したseed・プロンプト指紋・入力長の組数。response_prefix は応答本文も一致した組数。生成上限は意図的に比較から除く。workspace_repeats は説明を無視し操作・入力・観測が同じ場合を記録する。repeated_texts は推論応答の完全一致で、操作の反復と異なる。残量による提出・作業打切りと、独立受入・出荷は別。受入資料なしの再生範囲は[共通手順](../../docs/studio.md)を参照。
