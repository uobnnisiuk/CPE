# E53　再検討と独立評価

[研究報告](../../docs/e53.md) ／ [事前条件](../../docs/e53-protocol.md) ／ [運転](../../docs/workspace.md)

[自由探索](wide.zip) ／ [引継ぎ](recast.zip) ／ [再検討](adaptive.zip) ／ [照合](adaptation.json) ／ [追加の境界検査](durability.json) ／ [独立受入](results.json) ／ [資源と工程別実績](comparison.json) ／ [異常試験](challenges.json) ／ [Python 3.12](python312.txt) ／ [3.14](python314.txt)。出荷なし。

対応する cpe-e53-v1 の隔離環境で実行する。

```sh
python3 -B studio_evidence.py check examples/e53 records/e53
python3 -B study_freedom.py records/e53 | diff - records/e53/comparison.json
python3 -B check_adaptation.py | diff - records/e53/adaptation.json
python3 -B verify_directory_product.py | diff - records/e53/durability.json
python3 -B challenge_workspace.py e53 | diff - records/e53/challenges.json
python3 -B -m unittest discover -s tests
```

非公開受入の再実行には check の末尾に保管済みの exam を指定し、同じ親に原審査票と封印を置く。公開範囲は製造の再生、道具・技術検査、判定・提供の整合まで。新規実験は[共通手順](../../docs/studio.md)で e48 を e53 に読み替え、別の空の作業域を使う。切戻しは新しい作業域で前版のタグとその記録を組にして再生する。本番の変更はない。
