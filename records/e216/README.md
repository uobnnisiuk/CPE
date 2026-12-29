# E216　日別の寄付と週別の変動

[事前条件](../../docs/e216-protocol.md) ／ [実測と採否](../../docs/e216.md) ／ [在庫と接続の事後診断](../../docs/e216-follow.md)

* [封印記録](campaign.json)、2方式・2 seedの4つのZIP、[受入](results.json)、[実物・比較・資源](capacity.json)、[独立成立の変化](movement.json)、[正負対照](calibration.json)、[改変検出](challenges.json)。全4運転で正式納品に至らず、出荷品なし。
* [在庫と受渡しの操作](carry.json)を固定し、[独立照合](carry-score.json)の後に[観測期間を延長](delayed.json)。いずれも研究担当が選んだ事後診断で、運転・受入の結果は変更していない。
* [Python 3.12](python312.txt) と [3.14](python314.txt) は各1,079件。E215と実装・試験が同じため、当時の全件記録を継承した。再生時に今回の注文と診断の実物を別に照合する。

全タグを保持したクローンで Linux x86-64、Python 3.12、libseccomp を使用。公開再生にはモデル不要。生成プログラムは隔離環境内でのみ実行する。

```sh
python3 -B verify_modeling.py e216
python3 -B study_impact215.py records/e216 --targeted | cmp - records/e216/capacity.json
git diff --exit-code c523505 cpe-e216-v1 -- cpe tests examples/e216 bench_studio.py studio_evidence.py exam_studio.py docs/e216-protocol.md study_impact215.py
git diff --exit-code cpe-e215-v1 cpe-e216-v1 -- cpe tests
```

全系列の再生は `./verify_e216_series.sh`。独立記録の保有者は `python3 -B verify_modeling.py e216 "$EXAMS"`。再推論はE176の既設設備と設定（E4_SERVER、E9_Q40）で、空の運転先に `python3 -B bench_studio.py examples/e216 "$NEW"`。原注文と公開例のみを使い、全運転の固定後に独立検査を行う。切戻しには cpe-e215-v1 と対応する記録を別展開。研究開始前は cpe-e213-v1。
