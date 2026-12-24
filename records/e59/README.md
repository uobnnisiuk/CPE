# E59　実生産と独立検証

[事前条件](../../docs/e59-protocol.md) ／ [受注](../../examples/e59/manifest.json) ／ [報告](../../docs/e59.md) ／ [入力と隔離](../../docs/measurement.md)

[Pythonを使うAgent](desk.zip) ／ [SQLiteも選べるAgent](query.zip)。どちらも表は正しく本文が不合格。出荷品は0件。

[判定・出荷](results.json) ／ [全注文の資源と構成](comparison.json) ／ [入力・プログラム・出力・執筆の照合](measurements.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。各方式のZIPは提出前の全実行で、G3に保留品や不合格品も含む。

Linux x86-64、libseccomp、Python 3.12.3、SQLite 3.45.1で cpe-e59-v1 を別展開し、ルートで実行する。モデル起動なし。3.14の試験は独立した回帰試験で、SQLite版が違えば実行証跡の一致を要求する検査は拒否する。

```sh
python3 -B studio_evidence.py check examples/e59 records/e59
python3 -B study_freedom.py records/e59 | diff - records/e59/comparison.json
python3 -B audit_measurements.py records/e59 | diff - records/e59/measurements.json
python3 -B challenge_workspace.py e59 | diff - records/e59/challenges.json
python3 -B -m unittest discover -s tests
```

公開証跡は制御、設備、独立技術検査と最終票・許可・納品の整合を再生する。意味審査の再照合には check の末尾に別保管の exam ディレクトリを指定する。親に匿名資料・両審査票・封印も必要。再生産は[運転手順](../../docs/studio.md)の e48 を e59 に置換し、新規の隔離作業域で実施する。再推論は別標本とする。切戻しは cpe-e58-v1 と当該台帳を別展開。既存本番への配備は行わない。
