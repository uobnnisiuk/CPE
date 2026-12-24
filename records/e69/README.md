# E69　実生産と独立検証

[事前条件](../../docs/e69-protocol.md) ／ [受注](../../examples/e69/manifest.json) ／ [報告](../../docs/e69.md) ／ [入力と隔離](../../docs/measurement.md)

[既知・旧版との照合](mirror.zip) ／ [最初の推論と構成切替](actions.json) ／ [各版の独立審査と選択例の再実行](versions.json) ／ [未使用の比較](../e69x/README.md) ／ [E64〜E69の照合](cycle.json)。採点原票を保管する隔離環境では `python3 -B audit_versions.py e69 "$EXAM" | diff - records/e69/versions.json` でも再検査できる。

[判定・出荷](results.json) ／ [全注文の資源と構成](comparison.json) ／ [主張と根拠の照合](lineage.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。各方式のZIPは提出前の全実行で、G3に保留品や不合格品も含む。

Linux x86-64、libseccomp、Python 3.12.3、SQLite 3.45.1で cpe-e69-v1 を別展開し、ルートで実行する。モデル起動なし。3.14の試験は独立した回帰試験で、SQLite版が違えば実行証跡の一致を要求する検査は拒否する。

```sh
python3 -B studio_evidence.py check examples/e69 records/e69
python3 -B study_freedom.py records/e69 | diff - records/e69/comparison.json
python3 -B audit_lineage.py e69 | diff - records/e69/lineage.json
python3 -B challenge_workspace.py e69 | diff - records/e69/challenges.json
python3 -B trace_actions.py e69 | diff - records/e69/actions.json
python3 -B study_e69.py | diff - records/e69/cycle.json
python3 -B -m unittest discover -s tests
```

公開証跡は制御、設備、独立技術検査と最終票・許可・納品の整合を再生する。意味審査の再照合には check の末尾に別保管の exam ディレクトリを指定する。親に匿名資料・両審査票・封印も必要。再生産は[運転手順](../../docs/studio.md)の e48 を e69 に置換し、新規の隔離作業域で実施する。再推論は別標本とする。切戻しは cpe-e68-v1 と当該台帳を別展開。既存本番への配備は行わない。
