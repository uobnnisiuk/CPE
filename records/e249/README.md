# E249　文字列資料と個別の担当

[実測・採否](../../docs/e249.md) ／ [事前条件と再固定](../../docs/e249-protocol.md) ／ [部分発注](../../docs/e249-follow.md) ／ [再発注](../../docs/e249-retry.md)

* 8b660c9で[2注文](../../examples/e249/manifest.json)を固定。初回の台帳不一致で停止し、b8bf15dで受入条件を維持して全方式の発注を再固定。47713ceで合流。最初の未承認台帳は別保管し、下記の実績に含めない。
* 8347022で照合手順、45527a0で[校正](calibration.json)、[順序](campaign.json)、[正式受入](results.json)、[操業と費用](production.json)、[独立再検査](production-score.json)、[担当](decisions.json)、[成立の得失](movement.json)、[改変検出と復旧](challenges.json)を固定。各ZIPが方式・開始別の全稿と証跡。aは71、bは83、未観測はnull。独立QAでの正式納品は0。独立資料と別担当の検査は非公開。
* 015444dで事後比較を固定し、ea5edbaで[16件の担当別発注と結合結果](duties.json)を閉じてから[独立照合](duties-score.json)。52d0a6fで次の比較を固定、0ec2c5fで[追加10推論と保持](retry.json)を閉じてから[結合後の独立照合](retry-score.json)。
* [映画83の結合稿](diagnostics/q2-83-same.py.txt)は同一枠を対にした事後診断用。SHA-256 `68ef033d5e5c880cedaebaa677c0edc171825429c93cf0c26c43c8e1b2a86ac3`。出荷判断なし。診断稿は行末の空白を含めて生成された版のまま保持した。別担当の監査で公開8件・独立48件と追加7,237入力での一致を確認。
* [Python 3.12](python312.txt) ／ [Python 3.14](python314.txt)。[発注の追加5試験](../../check_commission249.py)はモデルを使用しない。

```sh
python3 -B verify_modeling.py e249
PYTHONPATH=tests:. python3 -B check_commission249.py
git diff --exit-code 8b660c9 cpe-e249-v1 -- examples/e249
git diff --exit-code b8bf15d cpe-e249-v1 -- cpe tests examples/e249 docs/e249-protocol.md bench_studio.py studio_evidence.py exam_studio.py
git diff --exit-code 45527a0 cpe-e249-v1 -- records/e249/{calibration,campaign,challenges,decisions,movement,production-score,production,results}.json records/e249/products 'records/e249/*.zip'
git diff --exit-code 015444d cpe-e249-v1 -- cross_duties249.py docs/e249-follow.md
git diff --exit-code ea5edba cpe-e249-v1 -- records/e249/duties.json
git diff --exit-code 52d0a6f cpe-e249-v1 -- cross_retry249.py docs/e249-retry.md
git diff --exit-code 0ec2c5f cpe-e249-v1 -- records/e249/retry.json
```

全履歴は `./verify_e249_series.sh`。正規の独立資料による確認は `python3 -B verify_modeling.py e249 "$ROOT"`。切戻しは別作業先で `git worktree add --detach ../cpe-e248 cpe-e248-v1`。本番変更なし。
