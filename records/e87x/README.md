# E87x　既知の案内文の復元試験

[固定条件](../../docs/e87-protocol.md) ／ [全稿・作業・検査](recover.zip) ／ [判定・許可](results.json) ／ [操業費用](comparison.json) ／ [到達曲線](curve.json) ／ [診断](axes.json) ／ [来歴](lineage.json) ／ [異常試験](challenges.json)

E87 と同じ実装。対照の E86x は元のタグで照合する。[一括再生](../../verify_e87_series.sh)を参照。非公開票の再検証は同じタグで `python3 -B studio_evidence.py check examples/e87x records/e87x private/e87x/exam` を実行し、各診断は `python3 -B study_axes.py records/e87x private/e87x` で照合する。
