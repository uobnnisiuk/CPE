# E262　原因仮説、実物への変更、再制作の実測

[研究順序](../../docs/e262-protocol.md) ／ [独立した初稿読解](../../docs/e262-reading.md) ／ [結果と採否](../../docs/e262.md)

* ab03b4b、別読 bf29301 → 0be564d [位置、一括、指定行](site.json)と[独立集計](site-score.json)。位置だけでは元稿のまま。01faca6 → 88643a9 [担当単作](fresh.json)と[独立集計](fresh-score.json)。2dfafd3 → 3b34e58 [予測も添えた編集](evidence.json)と[独立集計](evidence-score.json)。
* ecd641e → 4c15071 [初稿の限定介入](scan.json)と[独立集計](scan-score.json)。b5f84f2 [実運転の途中機会](opportunity.json)は後続の実測を流用できるという意味を持たない。c3e3f53 → 9a80a10 [第4枠の別発注](retry.json)と[独立集計](retry-score.json)。
* a は71、b は83。null は独立の成立数などが未測定。原要求・実物・発注・応答・検査・時間を照合。既知比較で正式出荷なし。非公開の検査入力は公開記録に含めない。
* b5f84f2 で未使用比較用の生産コードと試験を固定。[3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e261-v1。

```sh
python3 -B verify_modeling.py e262
git diff --exit-code b5f84f2 cpe-e262-v1 -- cpe tests
```
