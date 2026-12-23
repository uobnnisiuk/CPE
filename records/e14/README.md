# E14　同じ発注の工程選択

[研究報告](../../docs/e14.md) ／ [発注文](../../examples/e14/orders.json) ／ [独立採点](../../docs/e14-grading.md) ／ [集計・各注文](results.json) ／ [12件の予備試験と32件の本試験](traces.zip) ／ [回帰](regression/)

[講座応募](products/course.zip) ／ [充電利用](products/charge.zip) ／ [採水記録](products/water.zip) ／ [ソフトウェア試験](products/build.zip)

各製品は両方式・全巡で同一。台帳には個別のG1・G2・G3、検査、許可、製品を含む。python3 -B audit_e14.py が当時のコミットごとに再検証し、外部の固定指紋と照合する。保存時刻を使い、生産時間自体は再計測しない。
