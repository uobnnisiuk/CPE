# E241　問題の捉え方と活動選択の実測

[結果と採否](../../docs/e241.md) ／ [事前条件](../../docs/e241-protocol.md) ／ [追加比較](../../docs/e241-follow.md) ／ [加工条件の先行技術](../../docs/imp-conditions.md)

* 59b2273で[注文と方式](../../examples/e241/manifest.json)を固定。[校正](calibration.json)、[順序](campaign.json)、[独立受入](results.json)、[各稿の得失](movement.json)、[発注・採否・費用](production.json)、[成立集合の推移](production-score.json)、[改変・復旧検査](challenges.json)を9b2cd1cで固定した。a は開始71、b は83。ZIPは全8方式・開始の生成と判断の来歴。公開全成立、正式納品とも0。未測定は null。
* [公開観測だけの発注](observation.json)は未使用運転と別に1299b8aで事前固定し、3944c7fで応答を固定して[独立再集計](observation-score.json)。[支援した接続](scope.json)はee64e2eで方法、21f29bbで実物を固定し[独立件数](scope-score.json)を確認した。いずれも操業や出荷に再投入しない。
* 別担当の追加監査は事前の原本を保ち、閉鎖後に新方式の発注と証拠の検算を追加。既知の方式名を仮定していた監査経路を切り替えた。同一の回収案が2運転で命令上限に到達したため公開・独立・結合で同じ停止を確認し、未観測・不採用として扱った。受入条件・契約・上限は変更していない。初回の集計で旧方式の分析器が方式集合不一致を検出し停止。独立採点を変えず固定済みのE241分析器で集計を再開した。
* 本体と試験はE240固定版と同一。[Python 3.12.3](python312.txt)、[3.14.11](python314.txt)は同一の回帰結果。Linux x86-64。非公開検査、追加監査、復元資料は別保管。正式な標準設備変更なし。

```sh
python3 -B verify_modeling.py e241
git diff --exit-code cpe-e240-v1 cpe-e241-v1 -- cpe tests
git diff --exit-code 59b2273 cpe-e241-v1 -- examples/e241 docs/e241-protocol.md bench_studio.py studio_evidence.py exam_studio.py
git diff --exit-code 9b2cd1c cpe-e241-v1 -- records/e241/results.json records/e241/production.json
git diff --exit-code 21f29bb cpe-e241-v1 -- records/e241/scope.json
```

履歴込みは `./verify_e241_series.sh`。正規の受入資料を復元した場合のみ `python3 -B verify_modeling.py e241 "$ROOT"` で再検査も実行する。切戻しは別作業先で `git worktree add --detach ../cpe-e240 cpe-e240-v1`。既存の本番環境と過去版は維持した。
