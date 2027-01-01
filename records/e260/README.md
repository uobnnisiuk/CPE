# E260　公開例からの変化予測と後続の再制作

[条件を固定した順序](../../docs/e260-protocol.md) ／ [実測・採否](../../docs/e260.md)

* 502881b で初回条件、a7812fe で[独立の読解](../../docs/e260-reading.md)を固定。836251b [変化予測](pilot.json)、49d34eb → aca3d77 [具体対](pairs.json)、3af43c9 → fede2d1 [引用](freedom.json)、899c870 → cf9d966 [原文候補](ground.json)。検査発注の trial.product は検査を当てる元の実物。回答は proposal。[提案別の照合と費用](screen.json)を参照。
* a648250 → 5b4c33a [研究側が対象を指定した観測と後続発注](repair.json)、[封印後の独立集計](repair-score.json)。24d7d9e [誤警告と未使用補助の除去](risk.json)、[独立集計](risk-score.json)。null は検査不能。非公開条件は隔離保管。既知比較で出荷なし。
* 6674a68 で未使用比較用の研究条件と試験を固定。[3.12](python312.txt) ／ [3.14](python314.txt)。公開再照合は以下。切戻しは別作業先で cpe-e259-v1。

```sh
python3 -B verify_modeling.py e260
git diff --exit-code 6674a68 cpe-e260-v1 -- cpe tests docs/e260-protocol.md
```
