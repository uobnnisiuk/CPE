# E18　照合と選定の実績

[研究報告](../../docs/e18.md)。各ZIPはCPEが実際に提供した6製品。台帳には直接注文、2巡の分割と一括、実際の中継資料を含む。実時間の測定は生産時、指紋と台帳の検査は生産後。

| 区分 | 注文件数 | 台帳 | 集計 |
|---|---:|---|---|
| 長音符で分割が不成立 | 32 | [初回](first/traces.zip) | [不成立](first/results.json) |
| 同じ4業務で再検証 | 32 | [修正後](repeat/traces.zip) | [既知](repeat/results.json) |
| 修正後に初めて使った2業務 | 16 | [独立確認](confirm/traces.zip) | [新規](confirm/results.json) |

[電子化](repeat/products/scans.zip) ／ [植物観察](repeat/products/flora.zip) ／ [ビルド処理量](repeat/products/builds.zip) ／ [乗車人数](repeat/products/transitlog.zip) ／ [印刷](confirm/products/ink.zip) ／ [映像](confirm/products/renderfarm.zip)

[初回対照](regression/independent.log) ／ [追加対照](regression/fresh.log) ／ [異常検証](regression/correction.log) ／ [保存物の照合](regression/replay.log) ／ [回帰](regression/3.12.3.log)
