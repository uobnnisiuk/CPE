# E245　注文内での再利用と独立受入

[実測と採否](../../docs/e245.md) ／ [事前条件](../../docs/e245-protocol.md) ／ [支援診断と追補](../../docs/e245-follow.md)

* 840baf4で[注文と方式](../../examples/e245/manifest.json)を固定。研究側への合流はf1dbfba。全20運転終了後に[校正](calibration.json)・[操業順](campaign.json)・[正式受入](results.json)・[得失](movement.json)・[発注と費用](production.json)・[独立再採点](production-score.json)・[見送りと同一性](decisions.json)・[改変検出と復旧](challenges.json)を5d786d8で固定。各ZIPは方式別・開始別の全稿と証跡。aは71、bは83。未測定はnull。
* [画廊の納品物](products/basereclaimb/q2/runs/dispatch/library.py.txt)は全10運転で同じ本文。SHA-256 は `8f716c71f9449b1daf9b0e6f01063043466e3ea806c09823931bfbbced34cb24`。出荷判断は各dispatchに記録。
* 2187540で[事後比較](../../cross_input245.py)の条件を固定。4a6f0e4で[新規6稿と公開観測](follow.json)を凍結し、[独立照合](follow-score.json)を実施。各方式の第2提案と初稿も併記。
* 1e33494で[支援と順序の対照](../../study_boundary245.py)を固定。fe47321で[4版](boundary.json)を閉じて[再採点](boundary-score.json)。[開始71](diagnostics/ordered-a.py.txt)と[開始83](diagnostics/ordered-b.py.txt)の添付版は研究記録で、正式納品に含めない。
* [Python 3.12](python312.txt)・[3.14](python314.txt)の回帰は同じ本体と試験のE244と共有。別担当の監査・追加照合と非公開検査は別保管。

```sh
python3 -B verify_modeling.py e245
git diff --exit-code cpe-e244-v1 cpe-e245-v1 -- cpe tests
git diff --exit-code 840baf4 cpe-e245-v1 -- examples/e245 docs/e245-protocol.md bench_studio.py studio_evidence.py exam_studio.py
git diff --exit-code 5d786d8 cpe-e245-v1 -- records/e245/{calibration,campaign,challenges,decisions,movement,production-score,production,results}.json records/e245/products 'records/e245/*.zip'
git diff --exit-code 2187540 cpe-e245-v1 -- cross_input245.py
git diff --exit-code 4a6f0e4 cpe-e245-v1 -- records/e245/follow.json
git diff --exit-code 1e33494 cpe-e245-v1 -- study_boundary245.py docs/e245-follow.md
git diff --exit-code fe47321 cpe-e245-v1 -- records/e245/boundary.json
```

履歴込みは `./verify_e245_series.sh`。正規の非公開資料がある場合は `python3 -B verify_modeling.py e245 "$ROOT"` で再採点。切戻しは別作業先で `git worktree add --detach ../cpe-e244 cpe-e244-v1`。本番変更なし。
