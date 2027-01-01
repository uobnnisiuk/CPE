# E248　担当と原資料の対応

[結果](../../docs/e248.md) ／ [探索・選抜](../../docs/e248-protocol.md) ／ [編集](../../docs/e248-writing.md) ／ [既存納品の維持](../../docs/e248-preserve.md)

* e9a3a69で探索・選抜を固定。7a92c16で[試験生産と選抜](trials.json)を閉じてから[独立照合](scores.json)。b8b574eで操業側を固定し、比較の再実行時の上書きを防止。[発注照合](dispatch.json)で当時と異なる発注に当時の応答を当てない。
* 1305bb5で[局所編集](../../cross_writing248.py)、5b9f9ddで[匿名読解の手続き](../../study_writing248.py)を固定。5fb5185で[全文と発注](writing.json)を閉じ、[読解A](reading-a.json)と[読解B](reading-b.json)を[照合](readings.json)。受入や選抜には使わない。
* 41cce69で既知の追試を固定、d04aca5で[売店の運転](preserve.json)を閉じてから[独立照合](preserve-score.json)。新しい納品の申告はない。[Python 3.12](python312.txt) ／ [Python 3.14](python314.txt)。

```sh
python3 -B verify_modeling.py e248
git diff --exit-code e9a3a69 cpe-e248-v1 -- cpe/studio/conditions.py docs/e248-protocol.md
git diff --exit-code b8b574e cpe-e248-v1 -- cpe tests cross_assignment248.py
git diff --exit-code 7a92c16 cpe-e248-v1 -- records/e248/trials.json
git diff --exit-code 1305bb5 cpe-e248-v1 -- cross_writing248.py
git diff --exit-code 5b9f9dd cpe-e248-v1 -- docs/e248-writing.md study_writing248.py
git diff --exit-code 5fb5185 cpe-e248-v1 -- records/e248/writing.json
git diff --exit-code 41cce69 cpe-e248-v1 -- docs/e248-preserve.md cross_preserve248.py
git diff --exit-code d04aca5 cpe-e248-v1 -- records/e248/preserve.json
```

全履歴は `./verify_e248_series.sh`。独立資料を含む照合は `python3 -B verify_modeling.py e248 "$ROOT"`。切戻しは別作業先で `git worktree add --detach ../cpe-e247 cpe-e247-v1`。本番変更なし。
