# E253　未使用比較と封印後の診断

[結果と判断](../../docs/e253.md) ／ [事前条件](../../docs/e253-protocol.md) ／ [注文と運転順](../../examples/e253/manifest.json)

* 49b3710で生産コード、21ceab5で入稿と比較、610d34cで受渡しの追跡を固定。標準4B、各5推論、a=71・b=83。制御・集計担当は全24運転が終了してから注文と成績を開いた。
* 5b91abfで[校正](calibration.json)、[運転](campaign.json)、[正式受入](results.json)、[各稿・資源](production.json)、[独立成立](production-score.json)、[観測から発注への経路](decisions.json)、[単独発注](duties.json)、[単独の独立照合](duties-score.json)、[成立の得失](movement.json)を固定。各ZIPはG1、全発注、観測、採否と来歴。単独発注の機会なし。ed10453で[台帳改変の拒否・復旧](challenges.json)も完了。正式納品なし。独立入力は非公開。
* [売店の既知再運転](../../docs/e253-preservation.md)は7df02a7で計画固定。a17cdbfで[全発注と結果](preserve.json)を固定後、[独立照合](preserve-score.json)。ここでの記録は通常の新規運転・出荷と区別する。
* [読書の受渡し](../../docs/e253-projection.md)は3669ba3で方法、f3c3d0aで[本体を保持した別稿](projection.json)を固定後、[独立再照合](projection-score.json)。公開の型不一致を根拠にした研究担当による支援。別担当による追加照合も両稿で6,524入力一致。
* [送迎の発注条件](../../docs/e253-scan.md)はaef7dfbで固定。69972c6で[全4応答](scan.json)を固定後、[独立照合](scan-score.json)。null は未観測。いずれも事後診断で出荷なし。
* [3.12](python312.txt) ／ [3.14](python314.txt)。E252と生産コード・試験が同一であることを確認し、その回帰記録を共用。公開の再演は以下。非公開の照合は隔離保管先で実施する。

```sh
python3 -B verify_modeling.py e253
git diff --exit-code 21ceab5 cpe-e253-v1 -- cpe tests examples/e253 bench_studio.py studio_evidence.py exam_studio.py
```

切戻しは別の作業先で cpe-e252-v1 を展開する。比較用2方式を含まない版は cpe-e251-v1。過去の正式判定と既存本番は変更していない。
