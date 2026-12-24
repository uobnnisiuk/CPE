# E47　先行調査の独立検証

[通常](agent.zip) ／ [調査先行](inquiry.zip) ／ [判定](results.json) ／ [比較](paired.json) ／ [E45からの観測](traces.json) ／ [採否](../../docs/e47.md)

保守1件に非公開12例を追加。文章・数学の12稿に独立2者を割り当て1稿で不一致。研究用の正式な提供は products 以下のみ。拒否した稿や提案はZIP内のG3およびイベントに保持する。AI審査の同系統性と採点用データ準備の負荷が残る。

```sh
git worktree add --detach ../check47 cpe-e47-v1
cd ../check47
python3 -B studio_evidence.py check examples/e47 records/e47
python3 -B study_studio.py records/e47 | diff - records/e47/paired.json
python3 -B trace_studio.py | diff - records/e47/traces.json
```

再生と非公開再採点の区別は[E45](../e45/README.md)と同じ。切戻しは cpe-e46-v1 を別作業域に展開。
