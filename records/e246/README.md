# E246　成立前提と今回の仕事

[結果](../../docs/e246.md) ／ [比較条件](../../docs/e246-protocol.md) ／ [追試の固定](../../docs/e246-withdraw.md)

* cc548bcで発注比較、319da7cで操業条件を固定。[既知比較](known.json)はbdb6125で閉じてから[独立集計](scores.json)。[操業時の判断の再現](dispatch.json)は実際に得た応答がある範囲だけ。未知注文の成績を含まない。
* f6ded4cで情報を外す[追試](../../cross_minimum246.py)を固定。75bc3f5で[実物と公開観測](removed.json)を閉じてから[独立集計](removed-score.json)。未観測はnull。採点のやり直しによる出荷なし。
* [Python 3.12](python312.txt) ／ [Python 3.14](python314.txt)。公開再生に追加推論は不要。

```sh
python3 -B verify_modeling.py e246
git diff --exit-code 319da7c cpe-e246-v1 -- cpe tests docs/e246-protocol.md cross_role246.py
git diff --exit-code bdb6125 cpe-e246-v1 -- records/e246/known.json
git diff --exit-code f6ded4c cpe-e246-v1 -- docs/e246-withdraw.md cross_minimum246.py
git diff --exit-code 75bc3f5 cpe-e246-v1 -- records/e246/removed.json
```

全履歴は `./verify_e246_series.sh`。正規の独立資料による再検査は `python3 -B verify_modeling.py e246 "$ROOT"`。切戻しは別作業先で `git worktree add --detach ../cpe-e245 cpe-e245-v1`。本番変更なし。
