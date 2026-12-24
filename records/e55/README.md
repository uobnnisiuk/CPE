# E55　修正時の文脈と未使用課題

[研究報告](../../docs/e55.md) ／ [事前条件](../../docs/e55-protocol.md) ／ [運転](../../docs/workspace.md) ／ [既知例](../e55x/README.md)

- [研究出荷した原稿](products/rebuild/reply/runs/dispatch/article.txt) ／ [出典の問題](support.md) ／ [判定証跡](products/rebuild/reply/runs/dispatch/evidence.json) ／ [出荷許可](products/rebuild/reply/runs/dispatch/permit.json)。原稿には引用の不足があり、顧客への送付や実運用を前提にしない。
- [通常](wide.zip) ／ [旧稿を参照](prospective.zip) ／ [再構成](rebuild.zip) ／ [判定](results.json) ／ [資源](comparison.json) ／ [介入直前の一致](contexts.json) ／ [全工程集計](cycle.json)。
- [異常試験](challenges.json) ／ [Python 3.12](python312.txt) ／ [3.14](python314.txt)。

cpe-e55-v1 の隔離環境で実行する。

```sh
python3 -B studio_evidence.py check examples/e55 records/e55
python3 -B study_freedom.py records/e55 | diff - records/e55/comparison.json
python3 -B challenge_workspace.py e55 | diff - records/e55/challenges.json
python3 -B check_rebuild.py | diff - records/e55/contexts.json
python3 -B study_e52_e55.py | diff - records/e55/cycle.json
python3 -B -m unittest discover -s tests
```

非公開受入を再現するには check の末尾に当時の exam ディレクトリを指定し、同じ親に原審査票と封印を置く。公開範囲は製造の再生、道具・技術検査、判定・提供の整合まで。新規実験は[共通手順](../../docs/studio.md)で e48 を e55 に読み替え、別の空の作業域を使う。
