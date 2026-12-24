# E54　検査設計と未使用課題

[研究報告](../../docs/e54.md) ／ [事前条件](../../docs/e54-protocol.md) ／ [運転](../../docs/workspace.md)

[自由探索](wide.zip) ／ [候補を伏せた検査設計](prospective.zip) ／ [既知3件](../e54x/README.md) ／ [両試験の推論・観測照合](probes.json) ／ [追加の境界検査](durability.json) ／ [独立受入](results.json) ／ [資源と工程別実績](comparison.json) ／ [異常試験](challenges.json) ／ [Python 3.12](python312.txt) ／ [3.14](python314.txt)。出荷なし。

対応する cpe-e54-v1 の隔離環境で実行する。

```sh
python3 -B studio_evidence.py check examples/e54 records/e54
python3 -B study_freedom.py records/e54 | diff - records/e54/comparison.json
python3 -B check_forecast.py | diff - records/e54/probes.json
python3 -B verify_receipt_product.py | diff - records/e54/durability.json
python3 -B challenge_workspace.py e54 | diff - records/e54/challenges.json
python3 -B -m unittest discover -s tests
```

非公開受入の再実行には check の末尾に保管済みの exam を指定し、同じ親に原審査票と封印を置く。公開範囲は製造の再生、道具・技術検査、判定・提供の整合まで。新規実験は[共通手順](../../docs/studio.md)で e48 を e54 に読み替え、別の空の作業域を使う。切戻しは新しい作業域で前版のタグとその記録を組にして再生する。本番の変更はない。
