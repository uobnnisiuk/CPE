# E213　既存設備を組み合わせる機会を調べる限定標本

[正式納品したPythonモジュール](products/baseadapta/q1/runs/dispatch/library.py.txt) ／ [注文](../../examples/e213/q1.json) ／ [実測と採否](../../docs/e213.md) ／ [事前条件](../../docs/e213-protocol.md)

* [封印した運転](campaign.json)、4件のZIPと[独立受入](results.json)、[対応する途中稿と資源](capacity.json)、[独立成立の変化](movement.json)、[較正](calibration.json)、[改変検出](challenges.json)。出荷した版はbaseadaptaの第4稿。運転条件に応じて隔離して扱う。
* 出荷後の[追試条件](../../docs/e213-follow.md)、[部品の交換と従来の次稿](follow.json)、[独立照合](follow-score.json)、[公開試験を通る2案の選択](witness.json)。この比較で本来の出荷を差し替えていない。
* E212と生産コード、全テスト、実行・評価設備が同一であることを版間照合。[3.12](python312.txt) と [3.14](python314.txt) の各1,074件はE212の試験記録を継承。E213は注文・測定・診断の追加で、回帰を二重に計上しない。

Linux x86-64、Python 3.12、libseccomp、全タグを保持したクローンで公開再生。生成プログラムの直接実行は避ける。再生にモデルは不要。

```sh
python3 -B verify_modeling.py e213
python3 -B study_impact212.py records/e213 --paired | cmp - records/e213/capacity.json
git diff --exit-code cpe-e212-v1 cpe-e213-v1 -- cpe tests bench_studio.py studio_evidence.py exam_studio.py
```

全系列の公開再生は `./verify_e213_series.sh`。独立記録の保有者は `python3 -B verify_modeling.py e213 "$EXAMS"`。再推論はE176と同じ E4_SERVER、E9_Q40 を照合し、別の空の運転先で `python3 -B bench_studio.py examples/e213 "$NEW"`。既知の追試は各crossスクリプトのrunに別々の空の運転先を渡す。事後の診断・独立検査を通常制作に渡さない。切戻しは cpe-e212-v1 と同版の記録を別展開。今回の研究前に戻る場合は cpe-e210-v1 を使用。
