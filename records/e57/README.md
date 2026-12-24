# E57　経験の有無を変えた未使用比較

[事前条件](../../docs/e57-protocol.md) ／ [結果・採否](../../docs/e57.md) ／ [実注文](../../examples/e57/manifest.json)

[通常](wide.zip) ／ [経験なし](fluid.zip) ／ [経験あり](transfer.zip) は初稿・末稿・全作業台帳を含む。提供物の有無は [出荷結果](results.json) による。[資源と先頭一致](comparison.json) ／ [構成](assembly.json) ／ [介入の再計算と次版候補](transfer.json) ／ [追加検査](poster.json) ／ [異常検証](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

隔離展開した cpe-e57-v1 のルートで以下を実行。

```sh
python3 -B learn_methods.py | diff - cpe/studio/methods.json
python3 -B studio_evidence.py check examples/e57 records/e57
python3 -B study_freedom.py records/e57 | diff - records/e57/comparison.json
python3 -B challenge_workspace.py e57 | diff - records/e57/challenges.json
python3 -B audit_assembly.py e57 | diff - records/e57/assembly.json
python3 -B audit_transfer.py | diff - records/e57/transfer.json
python3 -B verify_poster_product.py | diff - records/e57/poster.json
python3 -B -m unittest discover -s tests
```

公開再生は製造、技術検査、判定と出荷の整合まで。非公開再検査では check の末尾に当時の exam を指定し、同じ親に審査票と封印を置く。実機再生産は[研究運転](../../docs/studio.md)で e48 を e57 に変更し、新規作業域を使う。切戻しは cpe-e56-v1 と対応台帳の別展開。探索データの次版候補は `python3 -B learn_methods.py e57` で生成できる。出力を現用の経験版に上書きしない。
