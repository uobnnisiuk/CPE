# E69 未使用比較　実生産と独立検証

[事前条件](../../docs/e69-protocol.md) ／ [受注](../../examples/e69x/manifest.json) ／ [報告](../../docs/e69.md) ／ [入力と隔離](../../docs/measurement.md)

[対照の記録](redirect.zip) ／ [実験の記録](mirror.zip) ／ [各版の事後検査](versions.json) ／ [対照の納品物](products/redirect/change/runs/dispatch/module.py.txt) ／ [実験の納品物](products/mirror/change/runs/dispatch/module.py.txt)。非公開原票による照合は `python3 -B audit_versions.py e69x "$EXAM" | diff - records/e69x/versions.json`。同じ製品に二方式の許可を転用せず、実行別に照合する。

[判定・出荷](results.json) ／ [全注文の資源と構成](comparison.json) ／ [主張と根拠の照合](lineage.json) ／ [異常試験](challenges.json) ／ [3.12](../e69/python312.txt) ／ [3.14](../e69/python314.txt)。各方式のZIPは提出前の全実行で、G3に保留品や不合格品も含む。

Linux x86-64、libseccomp、Python 3.12.3、SQLite 3.45.1で cpe-e69-v1 を別展開し、ルートで実行する。モデル起動なし。3.14の試験は独立した回帰試験で、SQLite版が違えば実行証跡の一致を要求する検査は拒否する。

```sh
python3 -B studio_evidence.py check examples/e69x records/e69x
python3 -B study_freedom.py records/e69x | diff - records/e69x/comparison.json
python3 -B audit_lineage.py e69x | diff - records/e69x/lineage.json
python3 -B challenge_workspace.py e69x | diff - records/e69x/challenges.json
python3 -B -m unittest discover -s tests
```

公開証跡は制御、設備、独立技術検査と最終票・許可・納品の整合を再生する。意味審査の再照合には check の末尾に別保管の exam ディレクトリを指定する。親に匿名資料・両審査票・封印も必要。再生産は[運転手順](../../docs/studio.md)の e48 を e69x に置換し、新規の隔離作業域で実施する。再推論は別標本とする。切戻しは cpe-e68-v1 と当該台帳を別展開。既存本番への配備は行わない。
