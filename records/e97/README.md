# E97　実生産と独立検証

[事前条件](../../docs/e97-protocol.md) ／ [受注](../../examples/e97/manifest.json) ／ [報告](../../docs/e97.md) ／ [入力と隔離](../../docs/measurement.md)

[上限を広げたE96](roomier.zip) ／ [試作と合成](foothold.zip) ／ [統合曲線](curve.json) ／ [各部品の独立判定](units.json) ／ [旧上限との比較と公開例の保持](prefix.json) ／ [出荷物](products)

ソフトウェアの事後受入は隔離した非公開試験。自由回答の匿名審査は対象0件。旧版比較はE96の公開記録を使う。別保管の試験がある場合は study_units.py records/e97 の第2引数に exam を指定し、calibrate_library.py examples/e97 にも同じディレクトリを指定する。後者には親ディレクトリの controls.json も必要。

[判定・出荷](results.json) ／ [全注文の資源と構成](comparison.json) ／ [主張と根拠の照合](lineage.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。各方式のZIPは提出前の全実行で、G3に保留品や不合格品も含む。

Linux x86-64、libseccomp、Python 3.12.3、SQLite 3.45.1で cpe-e97-v1 を別展開し、ルートで実行する。モデル起動なし。3.14の試験は独立した回帰試験で、SQLite版が違えば実行証跡の一致を要求する検査は拒否する。

```sh
python3 -B studio_evidence.py check examples/e97 records/e97
python3 -B study_freedom.py records/e97 | diff - records/e97/comparison.json
python3 -B audit_lineage.py e97 | diff - records/e97/lineage.json
python3 -B challenge_workspace.py e97 | diff - records/e97/challenges.json
python3 -B study_library.py records/e97 | diff - records/e97/curve.json
python3 -B study_prefix.py | diff - records/e97/prefix.json
python3 -B -m unittest discover -s tests
```

公開証跡は制御、設備、独立技術検査と最終票・許可・納品の整合を再生する。意味審査の再照合には check の末尾に別保管の exam ディレクトリを指定する。親に匿名資料・両審査票・封印も必要。再生産は[運転手順](../../docs/studio.md)の e48 を e97 に置換し、新規の隔離作業域で実施する。再推論は別標本とする。切戻しは cpe-e96-v1 と当該台帳を別展開。既存本番への配備は行わない。
