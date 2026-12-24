# E38　製品と独立受入

[固定](fixed.zip) ／ [方式選択](adaptive.zip) の各注文名/runs/job/delivery.zip に製品 solution.py を保存。拒否注文には製品がない。入力と追加QA、route.json、G1〜G3、試行、検査、許可、親版、消費計測を同梱した。生産資産も合成時に限り収録。独立受入は[固定](fixed.json) ／ [方式選択](adaptive.json)、[再採点ログ](replay.txt)、[回帰](tests.txt)。

タグ cpe-e38-v1 で `python3 -B audit_dispatch.py`。既存ZIPを毎回一時領域へ展開し、方式選択、出荷、公開5例と追加12例を再検査。非公開は結果の整合のみ。保管者は `python3 -B audit_dispatch.py private/e38/exam` で別採点も実行できる。[研究報告](../../docs/e38.md)。
