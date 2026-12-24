# E51　通常方式の追加対照

[実施条件](../../docs/e51-supplement.md) ／ [主比較との対応](../../docs/e51.md) ／ [主比較の記録](../e51/README.md)

[従来枠](agent.zip) ／ [上限拡張](room.zip) ／ [自由探索](wide.zip) ／ [独立評価](results.json) ／ [比較](comparison.json)

主比較の出力を観測してから企画した6件の実測。どの方式にも成果物提供なし。主比較と同じ入力、同じ採点基準で、独立した審査票を使った。追加対照は探索扱いで、未使用件数を水増ししない。再生は cpe-e51-v1 で実行する。

```sh
python3 -B studio_evidence.py check examples/e51x records/e51x
python3 -B study_freedom.py records/e51x | diff - records/e51x/comparison.json
```

新規の実験に使う場合は[共通手順](../../docs/studio.md)で e48 を e51x に置き換える。
