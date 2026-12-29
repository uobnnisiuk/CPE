# E204　棄却しても使える処理を探す

[事前条件](../../docs/e204-protocol.md) ／ [研究結果](../../docs/e204.md) ／ [関連研究](../../docs/e204-literature.md) ／ [通常制作の材料](supply.json) ／ [選択と原稿](plans.json) ／ [固定後の独立成立](assessment.json) ／ [追加の公開対照](probes.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

既知の稿を使った診断で新規出荷はない。実行を拒否された原稿も含む。直接実行しない。Linux x86-64、Python 3.12、libseccomp、全タグを保持したクローンで以下を実行する。

```sh
python3 -B verify_modeling.py e204
python3 -B study_salvage204.py | cmp - records/e204/plans.json
python3 -B study_controls204.py | cmp - records/e204/probes.json
python3 -B study_supply204.py | cmp - records/e204/supply.json
```

全公開系列は `./verify_e204_series.sh`。権限を持つ担当は過去の独立記録を含む親で `python3 -B verify_modeling.py e204 "$EXAMS"` を実行し、公開判断を再計算してから追加案の独立成立も照合する。モデル・CAD・通信不要。全回帰の環境はE194と共通。切戻しは cpe-e203-v1 と元の台帳を別展開する。
