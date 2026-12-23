# E12　実際の出荷品と独立検査

[発注明細](../../examples/e12/orders.json) ／ [試験と解釈](../../docs/e12.md) ／ [注文別費用・検査・指紋](results.json) ／ [40件の台帳](traces.zip) ／ [回帰・CLI](regression/)

| 業務 | 原表 | 検査済みの出荷品 |
|---|---|---|
| 路線別の乗降・運賃 | [CSV](../../examples/e12/transit.csv) | [transit.zip](products/transit.zip) |
| 収穫の品種・最大値・同率 | [CSV](../../examples/e12/orchard.csv) | [orchard.zip](products/orchard.zip) |
| 分野・月別の投稿 | [CSV](../../examples/e12/journal.csv) | [journal.zip](products/journal.zip) |
| 劇場の入場者・演目・上演時間 | [CSV](../../examples/e12/stage.csv) | [stage.zip](products/stage.zip) |

合格は元の注文と独立に固定した全表の一致。架空のデータを使い、採点原票は別保管。納品物はZIP内の metrics.csv。公開資料での監査は python3 -B audit_e12.py で行う。
