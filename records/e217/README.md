# E217　状態の持越しを一度だけ変える実験

[初回の仮説](../../docs/e217-protocol.md) ／ [仮説変更と比較条件](../../docs/e217-follow.md) ／ [実測と採否](../../docs/e217.md)

* 既知35稿で[成立例の状態を保つ](state.json)場合と[成立例の出力を保つ](behavior.json)場合を比較。[前者](state-score.json)と[後者](behavior-score.json)の独立再採点は各提案の固定後。
* [過去243稿の適用機会とE216の再生](replay.json)、[生産順の版への独立再採点](replay-score.json)、[観測期間の延長](suffix.json)。[時点を選ばない直接対照](bounds.json)と[その独立再採点](bounds-score.json)。
* [同じ4稿への標準4Bの8応答](pairs.json)と[選択後の独立再採点](pairs-score.json)。いずれも診断。過去の運転結果や出荷状態は変わらない。
* [Python 3.12](python312.txt) と [3.14](python314.txt) は各1,085件。実装・試験の固定版は c464c26。

全タグを保持したクローンで Linux x86-64、Python 3.12、libseccomp を使用。公開再生にはモデル不要。生成プログラムは隔離設備でのみ実行する。

```sh
python3 -B verify_modeling.py e217
git diff --exit-code c464c26 cpe-e217-v1 -- cpe tests bench_studio.py studio_evidence.py exam_studio.py docs/e217-protocol.md study_retention217.py
```

全系列の再生は `./verify_e217_series.sh`。過去の独立記録の保有者は `python3 -B verify_modeling.py e217 "$EXAMS"`。追加の947入力の別計算は公開再生の対象外。4Bの再推論にはE176の既設設備と設定（E4_SERVER、E9_Q40）を使い、未使用の運転先で `python3 -B cross_delay217.py run "$NEW"`。切戻しは cpe-e216-v1 とその記録を別展開する。
