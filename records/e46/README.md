# E46　実証と再検証

[通常](agent.zip) ／ [点検方法の再利用](guided.zip) ／ [判定票](results.json) ／ [集計](paired.json) ／ [採否](../../docs/e46.md)

通常と改訂版の全8注文。正式提供は products 以下の2件。独立保守試験は新規12・16例と各公開例。文章は重複を除いた4稿を2セッションで匿名審査した。両群とも発注後の人間による修正・中継ゼロ。試験の作成と審査には別のAIを要した。課題ごとの試験用意なしで完全に自動検収できるとの意味ではない。

```sh
git worktree add --detach ../check46 cpe-e46-v1
cd ../check46
python3 -B studio_evidence.py check examples/e46 records/e46
python3 -B study_studio.py records/e46 | diff - records/e46/paired.json
```

監査範囲と非公開の再採点は[E45](../e45/README.md)と同様。運転は[事前条件](../../docs/e46-protocol.md)で python3 -B bench_studio.py examples/e46 新規ディレクトリ を使う。切戻しは cpe-e45-v1 を別作業域に展開する。
