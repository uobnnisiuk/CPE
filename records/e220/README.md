# E220　電話ブースの時間と利用報告

[生産条件](../../docs/e220-protocol.md) ／ [原要求からの判断](../../docs/e220-discovery.md) ／ [事後介入の範囲](../../docs/e220-follow.md) ／ [実測と採否](../../docs/e220.md)

* [運転一覧](campaign.json)、同階層の4つのZIP、[受入](results.json)、[正負対照](calibration.json)、[改変の検出](challenges.json)、[制作と資源](capacity.json)、[全稿の独立採点](movement.json)。正式納品はない。
* [原要求からの回答とモデル比較](projection.json)と[採点](projection-score.json)。[出力制約を変えた再試験](short.json)と[採点](short-score.json)。採点対象の製品がない場合は空の辞書とする。
* [共通の時間と集計の事後比較](clock.json)と[採点](clock-score.json)、[番号交換と判断の変更](swap.json)、[4Bによる変換選択](invariance.json)、[4Bによる式の制作と適用](slot.json)と[採点](slot-score.json)。いずれも過去の制作や出荷に戻さない。
* [Python 3.12](python312.txt)・[3.14](python314.txt) 各1,091件。生産実装と試験はE219と同じでその記録を継承。今回の生産と追加診断は別に検査する。

全タグを保持した Linux x86-64、Python 3.12、libseccomp のクローンで、生成したコードを隔離設備のみで扱う。公開再生にモデルは不要。

```sh
python3 -B verify_modeling.py e220
git diff --exit-code 8f7abd0 cpe-e220-v1 -- cpe tests examples/e220 bench_studio.py studio_evidence.py exam_studio.py docs/e220-protocol.md
git diff --exit-code cpe-e219-v1 cpe-e220-v1 -- cpe tests
```

全系列の公開再生は `./verify_e220_series.sh`。非公開記録の保有者は `python3 -B verify_modeling.py e220 "$EXAMS"`。E219と同じ既設設備の設定で再推論する場合は各保存先を新規とする。

```sh
python3 -B bench_studio.py examples/e220 "$NEW/live"
python3 -B cross_project220.py run "$NEW/owner" records/e220
python3 -B cross_project220.py run-short "$NEW/brief" records/e220
python3 -B cross_invariance220.py run "$NEW/choice"
python3 -B cross_slot220.py run "$NEW/expression"
```

最後の4件は封印済み運転を使う診断。非公開検査と別計算の実装は公開しない。切戻しには cpe-e219-v1 と対応する検査記録を別展開する。
