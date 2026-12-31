# E243　適用対象と加工条件の比較記録

[結果・採否](../../docs/e243.md) ／ [事前条件](../../docs/e243-protocol.md) ／ [事後比較](../../docs/e243-follow.md) ／ [IMP](../../docs/imp-conditions.md)

* 0d8ea46で[注文と方式](../../examples/e243/manifest.json)を固定。全24運転を閉じてから[校正](calibration.json)・[順序](campaign.json)・[正式受入](results.json)・[独立の得失](movement.json)・[反復と費用](production.json)・[再採点](production-score.json)・[発注と利用の根拠](decisions.json)・[改変検出と復旧](challenges.json)を3e32b11で固定。ZIPは各方式・開始の全稿と証跡。aが開始71、bが83。未測定はnull。
* 野鳥調査1注文を[従来局所](products/baseunitb/q1/runs/dispatch/library.py.txt)、[既設回収](products/basereclaimb/q1/runs/dispatch/library.py.txt)、[制御変更](products/basepivotworkb/q1/runs/dispatch/library.py.txt)で納品。本文はSHA-256 `6283861cfc6b03f36cf24f0d28ed2389f6c841fb30f93954cf4a3cd38fd7d58f` で同一。出荷の根拠は各dispatch内の記録。追加診断の稿は含めない。
* 2da1139で[追加発注](../../cross_supply243.py)を固定。独立判定に入る前に[対象と実物](supply.json)を2f527e0で固定した。[独立の得失](supply-score.json)を事後集計。最終評価や選抜への還流なし。
* 検査前に拒否された追加案だけを対象に、c0c32c4で[既設回収の適用](../../study_recovery243.py)を固定。42e8030で[別版と公開検査](recovery.json)を閉じ、[再検査](recovery-score.json)した。配送の[開始71](diagnostics/return-75.py.txt)・[開始83](diagnostics/return-85.py.txt)は実物添付による診断版。正式納品と別に保管する。
* Linux x86-64。E242と同じ本体と試験で[Python 3.12](python312.txt)、[3.14](python314.txt)の回帰を共有。別担当の校正・監査、非公開検査は別保管。

```sh
python3 -B verify_modeling.py e243
git diff --exit-code cpe-e242-v1 cpe-e243-v1 -- cpe tests
git diff --exit-code 0d8ea46 cpe-e243-v1 -- examples/e243 docs/e243-protocol.md bench_studio.py studio_evidence.py exam_studio.py
git diff --exit-code 3e32b11 cpe-e243-v1 -- records/e243/results.json records/e243/production.json records/e243/decisions.json
git diff --exit-code 2da1139 cpe-e243-v1 -- cross_supply243.py
git diff --exit-code 2f527e0 cpe-e243-v1 -- records/e243/supply.json
git diff --exit-code c0c32c4 cpe-e243-v1 -- docs/e243-follow.md study_recovery243.py
git diff --exit-code 42e8030 cpe-e243-v1 -- records/e243/recovery.json
```

履歴込みは `./verify_e243_series.sh`。正規の非公開資料がある場合は `python3 -B verify_modeling.py e243 "$ROOT"` で再採点。切戻しは別作業先で `git worktree add --detach ../cpe-e242 cpe-e242-v1`。本番への反映なし。
