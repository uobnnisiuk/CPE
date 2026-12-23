# E15　計画実績を照合した出荷品

[業務条件](../../docs/e15-grading.md) ／ [発注原本](../../examples/e15/orders.json) ／ [修正後40注文の台帳](traces.zip) ／ [実績と採否](results.json) ／ [回帰](regression/)

| 架空の業務 | 出荷した製品 | ZIP |
|---|---|---|
| 配送拠点の荷物数 | 差異表・要確認一覧・概況報告 | [freight](products/freight.zip) |
| 診療科と月の診療時間 | 同3点 | [clinic](products/clinic.zip) |
| 版と書名ごとの印刷部数 | 概況報告 | [press](products/press.zip) |
| 番組別の配信秒数 | 差異表・要確認一覧 | [stream](products/stream.zip) |

[初回の40注文と集計](first/)は既知の曖昧な列名を拒否する修正前の記録。新規評価は1回だけ。両版の80注文を保存。

各ZIPは製造側が提供したバイト列。個別発注の比較で検査側が一時的に同梱したものは納品しない。履歴とタグのあるコピーで python3 -B audit_e15.py を実行すると全注文の監査と検収を再現できる。
