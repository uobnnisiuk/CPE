# E251　担当別に始めた制作と再取得

[成果と採否](../../docs/e251.md) ／ [事前条件](../../docs/e251-protocol.md) ／ [担当経路](../../docs/e250-protocol.md) ／ [再取得](../../docs/e251-repeat.md) ／ [事後診断](../../docs/e251-follow.md)

* 2a2dfccで生産コード、0a2b16dで[注文](../../examples/e251/manifest.json)・比較を固定。未使用2注文・6方式・各2開始（a=71、b=83）。再取得診断の計画は開封前d5e3033、照合手順は2890eb9。研究担当は全24運転が終わるまで成績・資料を開いていない。
* 3bd1294で[校正](calibration.json)、[順序](campaign.json)、[正式受入](results.json)、[費用・全稿](production.json)、[独立再検査](production-score.json)、[担当と出所](duties.json)、[単独担当の事後照合](duties-score.json)、[成立の得失](movement.json)、[改変と復旧](challenges.json)を封印。単独担当は検査可能でないとき null。単独での独立成績は事後診断。公式の判定は全体に対して行った。
* [納品物](products)は展示会11運転。方式・開始別のZIPに原発注・全候補・来歴。例は[担当先行で得た連絡先を残して完成](products/baseunitfirstb/q2/runs/dispatch/library.py.txt)、[回収稿から連絡先を取り戻して完成](products/baseretuneb/q2/runs/dispatch/library.py.txt)。5実装すべて別担当の追加3,394入力で一致。独立資料・追加検査は非公開。
* c30baf5で[再取得](repeat.json)を固定後、[独立照合](repeat-score.json)。dcb9197で研究者が前提を指定した診断条件、fbde134で[範囲と切替の対照](boundary.json)を固定後、[照合](boundary-score.json)。[会場83](diagnostics/q1-83.py.txt)は出荷不可の診断実物。原生成の行末空白を含め記録と同一。SHA-256 は 3db73e4cf14d664027cafe9546cec85b7b6cee9ff4336abe28fbb3052a772b6d。
* [Python 3.12](python312.txt) ／ [3.14](python314.txt)。E250と生産コード・試験の最終版は同じで共通の試験記録を使用。12の方式・開始すべてで台帳を再演し、改変を拒否・復旧した。

```sh
python3 -B verify_modeling.py e251
git diff --exit-code 0a2b16d cpe-e251-v1 -- cpe examples/e251 bench_studio.py studio_evidence.py exam_studio.py
git diff --exit-code 2793760 cpe-e251-v1 -- tests
```

過去版は別の作業場所で cpe-e250-v1 を展開する。新規3方式を含まない基準は cpe-e249-v1。既存本番は変更していない。
