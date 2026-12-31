# E232　未使用注文と別標本での依頼の変更

[未使用の条件](../../docs/e232-protocol.md) ／ [既知の条件](../../docs/e232-known.md) ／ [結果と採否](../../docs/e232.md)

* [原要求](../../examples/e232/q1.json)、[校正](calibration.json)、[運転順](campaign.json)、[封印後の結果](results.json)。a は開始71、b は開始83。各ZIPに当時の依頼・推論・検査・G3の版と保持・停止がある。
* [制作と資源](capacity.json)、[独立集計](movement.json)、[依頼と観測](choices.json)、[全先行稿との比較](choices-score.json)、[改変検出・復旧](challenges.json)。observations の trials は各提案での比較の可否と実際の追加判断、recovery は拒否稿を保ったまま別の一組を取り出した記録、follow_up は G3 と照合した実際の追加情報と依頼先。pairs は各方式について seed ごとの依頼・応答・保持を照合する。
* proposal は提案そのもの、retained はその時点の保持、confirmed_new は過去の全稿を測定できてどの稿にもなかった成立。判定不能の条件を失敗とみなさない。観測できていた範囲を越えて成立した数は new_over_observed に分けた。
* [別の既知7運転](continued.json)と[固定後の評価](continued-score.json)。from_receipt が null の依頼だけ実推論。他は同じ設備・要求・生成条件の記録を使い、予算に含めた。独立成績 delta は refocus の最終と watch の最終との比較。既知診断は新たな納品に含めない。
* [次の依頼先だけを維持する追加診断](../../docs/e232-target.md)と[応答](target.json)・[独立照合](target-score.json)。対象変更の4件に限る。
* [封印後に名称の衝突を分離する条件](../../docs/e232-recovery.md)と[再構成した本文と公開判断](recovery.json)・[独立成績](recovery-score.json)。original は既存移植のみ、single は既設の名前変更、nested は診断用の限定的な変更も調べた場合。over_observed は元の測定できた稿と先行する回収案になかった成立。[以前の適用機会](scope.json)・[独立照合](scope-score.json)では同じ条件を過去88運転のうち関数参照で止まった運転に限った。
* [Python 3.12.3](python312.txt)と[3.14.11](python314.txt) は各1,165件。生産・試験ソースが同じ E231 dc332c5 の回帰を共用し、調査記録を別途再検算する。

全タグのある Linux x86-64、Python 3.12、libseccomp 環境での公開検算は次の通り。

```sh
python3 -B verify_modeling.py e232
git diff --exit-code cc4d793 cpe-e232-v1 -- cpe tests examples/e232 bench_studio.py studio_evidence.py exam_studio.py docs/e232-protocol.md
git diff --exit-code 724bee5 cpe-e232-v1 -- cpe cross_visibility232.py study_visibility232.py docs/e232-known.md
git diff --exit-code 18d31bc cpe-e232-v1 -- cross_target232.py docs/e232-target.md
git diff --exit-code cpe-e231-v1 cpe-e232-v1 -- cpe tests
```

独立検査を保有する環境は `python3 -B verify_modeling.py e232 "$EXAMS"` で照合する。全系列の入口は `./verify_e232_series.sh`。新たに実測するときは既設の E4_SERVER と E9_Q40 を指定し、`python3 -B bench_studio.py examples/e232 "$NEW"`、既知比較は `python3 -B cross_visibility232.py run "$OTHER"`、追加診断は `python3 -B cross_target232.py run "$THIRD"` を別の未使用の出力先に実行する。切戻しは cpe-e231-v1、研究開始時点は cpe-e230-v1 を当時の資料と別展開する。
