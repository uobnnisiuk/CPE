# E60　実生産と独立検証

[事前条件](../../docs/e60-protocol.md) ／ [受注](../../examples/e60/manifest.json) ／ [報告](../../docs/e60.md) ／ [入力と隔離](../../docs/measurement.md)

[方式を再構成した試行](field.zip) ／ [設備選択と派生量](field.json) ／ [E59の独立対照](../e59/README.md)。既知の注文のみ。出荷なし。

[判定・出荷](results.json) ／ [全注文の資源と構成](comparison.json) ／ [入力・プログラム・出力・執筆の照合](measurements.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。各方式のZIPは提出前の全実行で、G3に保留品や不合格品も含む。

Linux x86-64、libseccomp、Python 3.12.3、SQLite 3.45.1で cpe-e60-v1 を別展開し、ルートで実行する。モデル起動なし。3.14の試験は独立した回帰試験で、SQLite版が違えば実行証跡の一致を要求する検査は拒否する。

```sh
python3 -B studio_evidence.py check examples/e60 records/e60
python3 -B study_freedom.py records/e60 | diff - records/e60/comparison.json
python3 -B audit_measurements.py records/e60 | diff - records/e60/measurements.json
python3 -B challenge_workspace.py e60 | diff - records/e60/challenges.json
python3 -B learn_measurements.py | diff - cpe/studio/measurements.json
python3 -B audit_field.py records/e60 | diff - records/e60/field.json
python3 -B -m unittest discover -s tests
```

公開証跡は制御、設備、独立技術検査と最終票・許可・納品の整合を再生する。意味審査の再照合には check の末尾に別保管の exam ディレクトリを指定する。親に匿名資料・両審査票・封印も必要。再生産は[運転手順](../../docs/studio.md)の e48 を e60 に置換し、新規の隔離作業域で実施する。再推論は別標本とする。切戻しは cpe-e59-v1 と当該台帳を別展開。既存本番への配備は行わない。
