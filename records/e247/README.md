# E247　未使用の分析と通常注文

[実測・採否](../../docs/e247.md) ／ [事前条件](../../docs/e247-protocol.md) ／ [運転後の診断](../../docs/e247-follow.md)

* e2e1426で[注文と対照](../../examples/e247/manifest.json)を固定。研究側への合流はff00781。16運転後、b8748c0で[校正](calibration.json)・[操業順](campaign.json)・[正式受入](results.json)・[得失](movement.json)・[発注と費用](production.json)・[独立再採点](production-score.json)・[発注前の根拠](decisions.json)・[改変検出と復旧](challenges.json)を固定。各ZIPには方式別・開始別の全稿と証跡。aは71、bは83。未測定はnull。
* 遊歩道の納品物は[開始71](products/basealonea/q1/runs/dispatch/library.py.txt)と[開始83](products/basealoneb/q1/runs/dispatch/library.py.txt)。それぞれのdispatchに出荷判断を記録。SHA-256は順に `db698cc257c00b7379bcf11b29ed47a27dfe69d3538d2e13588797bfa9f8483c` と `c691fe0a8e530077dffa66173b1a1ad90e7b58cd3ff66ea001614f4dd3fd3a1f`。
* 82abab4で[担当範囲の比較](../../cross_brief247.py)を事後診断として固定。cb3de3bで[8実推論と従来4発注の比較](brief.json)を閉じ、[独立再採点](brief-score.json)を実施。追加出荷なし。
* [Python 3.12](python312.txt)・[3.14](python314.txt)の回帰は同じ本体と試験のE246と共有。非公開検査、別担当の監査と追加照合は別保管。

```sh
python3 -B verify_modeling.py e247
git diff --exit-code cpe-e246-v1 cpe-e247-v1 -- cpe tests
git diff --exit-code e2e1426 cpe-e247-v1 -- examples/e247 docs/e247-protocol.md bench_studio.py studio_evidence.py exam_studio.py
git diff --exit-code b8748c0 cpe-e247-v1 -- records/e247/{calibration,campaign,challenges,decisions,movement,production-score,production,results}.json records/e247/products 'records/e247/*.zip'
git diff --exit-code 82abab4 cpe-e247-v1 -- cross_brief247.py docs/e247-follow.md
git diff --exit-code cb3de3b cpe-e247-v1 -- records/e247/brief.json
```

全履歴は `./verify_e247_series.sh`。正規の独立資料による再検査は `python3 -B verify_modeling.py e247 "$ROOT"`。切戻しは別作業先で `git worktree add --detach ../cpe-e246 cpe-e246-v1`。本番変更なし。
