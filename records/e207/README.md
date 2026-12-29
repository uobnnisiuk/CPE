# E207　利用側を補う既知診断

[条件](../../docs/e207-protocol.md) ／ [実測と採否](../../docs/e207.md) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

[4Bの依頼・応答・組立・公開検査](projection.json)と[独立成立数](projection-score.json)、[呼出側と入力変換](plans.json)と[独立成立数](assessment.json)、[適用範囲の検討](span.json)と[独立成立数](span-score.json)。選択に使う公開例の結果、診断用介入、事後照合を区別する。製品の出荷はない。生成物は直接実行しない。

Linux x86-64、Python 3.12、libseccompと各タグを含むクローンで照合。推論の再実行は不要。

```sh
python3 -B verify_modeling.py e207
python3 -B cross_projection207.py check records/e207/projection.json | cmp - records/e207/projection.json
python3 -B study_bridge207.py | cmp - records/e207/plans.json
python3 -B study_span207.py | cmp - records/e207/span.json
```

全系列は `./verify_e207_series.sh`。権限のある担当は過去の受入記録を含む親を指定し `python3 -B verify_modeling.py e207 "$EXAMS"`。切戻しは基準 cpe-e206-v1 と元の台帳を別展開。全回帰の環境はE194と共通。標準設備・本番の変更なし。
