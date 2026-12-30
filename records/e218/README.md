# E218　ランニングクラブの周回記録とバッジ

[事前条件](../../docs/e218-protocol.md) ／ [実測・採否](../../docs/e218.md) ／ [事後実験の範囲](../../docs/e218-follow.md)

* [運転](campaign.json)、2方式・2 seedの4つのZIP、[受入](results.json)、[制作・資源比較](capacity.json)、[全稿の独立成立](movement.json)、[正負対照](calibration.json)、[改変検出](challenges.json)。正式納品なし。
* [短い入力での測定と4Bの追加4応答](prefix.json)、[固定後の独立採点](prefix-score.json)。
* [別の走者を挿入する反例と研究担当が指定した16案](scope.json)、[固定後の独立採点](scope-score.json)、[公開全成立案への全72挿入](insertion.json)。いずれも事後診断。受入と出荷の判断に使用していない。
* [Python 3.12](python312.txt) と [3.14](python314.txt) 各1,085件。E217と生産実装・試験が同じため記録を継承。今回の生産と診断は別に再生する。

全タグを保持したクローンで Linux x86-64、Python 3.12、libseccomp を使用。生成プログラムは隔離設備でのみ実行する。公開再生にはモデル不要。

```sh
python3 -B verify_modeling.py e218
python3 -B study_impact215.py records/e218 --intervention | cmp - records/e218/capacity.json
git diff --exit-code 699e749 cpe-e218-v1 -- cpe tests examples/e218 bench_studio.py studio_evidence.py exam_studio.py docs/e218-protocol.md
git diff --exit-code cpe-e217-v1 cpe-e218-v1 -- cpe tests
```

全系列の再生は `./verify_e218_series.sh`。独立記録の保有者は `python3 -B verify_modeling.py e218 "$EXAMS"`。別の担当による1,635入力は公開再生の対象外。再推論はE176の既設設備と設定（E4_SERVER、E9_Q40）を使用し、別の空の運転先で `python3 -B bench_studio.py examples/e218 "$NEW"`。原注文と公開例で制作を全て終えてから独立検査する。追加診断だけを再推論する場合は `python3 -B cross_prefix218.py run records/e218 "$DIAGNOSTIC"`。切戻しには cpe-e217-v1 とその記録を別展開。開始前は cpe-e216-v1。
