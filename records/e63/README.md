# E63　実生産と独立検証

[事前条件](../../docs/e63-protocol.md) ／ [受注](../../examples/e63/manifest.json) ／ [報告](../../docs/e63.md) ／ [入力と隔離](../../docs/measurement.md)

[元の全文で測定・点検](lens.zip) ／ [選択した原文で測定・点検](split.zip) ／ [設備の選択](field.json) ／ [全工程集計と文脈検査](cycle.json) ／ [表の再計算](recount.json)

|出荷した合成依頼|方式|本文|添付表|
|---|---|---|---|
|学校劇の解説|lens|[本文](products/lens/a/runs/dispatch/report.txt)|[資料目録](products/lens/a/runs/dispatch/table.csv)|
|学校劇の解説|split|[本文](products/split/a/runs/dispatch/report.txt)|[資料目録](products/split/a/runs/dispatch/table.csv)|
|売店への供給判断|lens|[本文](products/lens/b/runs/dispatch/report.txt)|[実績比較](products/lens/b/runs/dispatch/table.csv)|

[判定・出荷](results.json) ／ [全注文の資源と構成](comparison.json) ／ [入力・プログラム・出力・執筆の照合](measurements.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。各方式のZIPは提出前の全実行で、G3に保留品や不合格品も含む。

Linux x86-64、libseccomp、Python 3.12.3、SQLite 3.45.1で cpe-e63-v1 を別展開し、ルートで実行する。モデル起動なし。3.14の試験は独立した回帰試験で、SQLite版が違えば実行証跡の一致を要求する検査は拒否する。

```sh
python3 -B studio_evidence.py check examples/e63 records/e63
python3 -B study_freedom.py records/e63 | diff - records/e63/comparison.json
python3 -B audit_measurements.py records/e63 | diff - records/e63/measurements.json
python3 -B challenge_workspace.py e63 | diff - records/e63/challenges.json
python3 -B learn_measurements.py | diff - cpe/studio/measurements.json
python3 -B audit_field.py records/e63 | diff - records/e63/field.json
python3 -B study_e63.py | diff - records/e63/cycle.json
python3 -B check_e63_tables.py | diff - records/e63/recount.json
python3 -B -m unittest discover -s tests
```

公開証跡は制御、設備、独立技術検査と最終票・許可・納品の整合を再生する。意味審査の再照合には check の末尾に別保管の exam ディレクトリを指定する。親に匿名資料・両審査票・封印も必要。再生産は[運転手順](../../docs/studio.md)の e48 を e63 に置換し、新規の隔離作業域で実施する。再推論は別標本とする。切戻しは cpe-e62-v1 と当該台帳を別展開。既存本番への配備は行わない。
