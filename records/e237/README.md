# E237　意味上の依存と利用先の照合

[研究結果と採否](../../docs/e237.md) ／ [事前固定](../../docs/e237-protocol.md) ／ [支援の範囲](../../docs/e237-scope.md)

* [既知84運転](known.json)に同じ実発注の先頭からの一致、G3上の候補の根拠、対象、検査、保持判断。基準E236、実装8fe1a02、公開判断a0301b3。その後に[独立集計](known-score.json)。変更または提案があった運転だけを再採点。over_observed は実際の先行稿、over_original は当時の全通常稿で観測した和を超えた数。unobserved は未測定。
* [供給元を外す診断](origin.json)と[スキャナーの全幅確認](domain.json)。[支援の公開条件](scope.json)はc80a472で固定し、[独立の得失](scope-score.json)と[前後の状態の反例](neighbors.json)を別途集計。支援は未使用の生産系に渡さない。
* Linux x86-64。既設環境で[Python 3.12.3](python312.txt)と[3.14.11](python314.txt)を隔離して回帰。履歴照合には過去の発注・応答のみを使用する。

```sh
python3 -B verify_modeling.py e237
git diff --exit-code 8fe1a02 cpe-e237-v1 -- cpe tests
git diff --exit-code a0301b3 cpe-e237-v1 -- study_chain237.py study_context235.py records/e237/known.json
git diff --exit-code c80a472 cpe-e237-v1 -- study_scope237.py records/e237/scope.json
```

履歴を含む確認は `./verify_e237_series.sh`。受入資料の復元権限がある場合だけ `python3 -B verify_modeling.py e237 "$ROOT"` でも照合する。非公開の検査と試行の実体は別保管。切戻しは新しい作業先で `git worktree add --detach ../cpe-e236 cpe-e236-v1`。既存の記録とタグを保全する。実運用への反映なし。
