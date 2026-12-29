# E210　既存の列を別の単位で利用する試験

[事前条件](../../docs/e210-protocol.md) ／ [実測](../../docs/e210.md) ／ [校正](calibration.json) ／ [受入](results.json) ／ [全対比較](capacity.json) ／ [途中稿](movement.json) ／ [改変検出](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

未使用1注文4運転。正式出荷なし。封印した生成物を直接実行しない。[過去稿での操作](prior.json)、[新規での操作](probe.json)、[独立照合](probe-score.json)を区別する。無効化は呼出しを残し、その戻り値を元の入力に上書きして同じ集計を実行する。呼出し自体を省いた費用効果は測れない。[封印後の追加診断](../../docs/e210-coupled.md)の[記録](coupled.json)と[判定](coupled-score.json)、[上流の出力説明を再掲した対照](role.json)と[判定](role-score.json)は通常生産に利用しない。

Linux x86-64、Python 3.12、libseccompと全タグのあるクローンで照合。追加推論は不要。

```sh
python3 -B verify_modeling.py e210
python3 -B study_block210.py report records/e210 | cmp - records/e210/capacity.json
python3 -B cross_coupled210.py check records/e210/coupled.json | cmp - records/e210/coupled.json
```

全公開系列は `./verify_e210_series.sh`。権限のある担当は過去分を含む独立記録の親で `python3 -B verify_modeling.py e210 "$EXAMS"`。別運転は[既存手順](../../docs/studio.md)のe48をe210に置換。切戻しは cpe-e209-v1 と元の台帳を別展開。E207以前へ戻すには cpe-e206-v1 を利用。回帰環境はE194と共通。
