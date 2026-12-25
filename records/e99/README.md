# E99　実生産と独立検証

[事前条件](../../docs/e99-protocol.md) ／ [受注](../../examples/e99/manifest.json) ／ [報告](../../docs/e99.md) ／ [入力と隔離](../../docs/measurement.md)

[E96上限拡大](roomier.zip) ／ [自己試験と条件保持](sustain.zip) ／ [統合曲線・自己試験](curve.json) ／ [独立部品判定](units.json) ／ [E97〜99比較](series.json) ／ [事後再検査 E97](retention-e97.json)・[E99](retention-e99.json)。納品0件。事後検査の再現は study_units.py と study_retention.py に対象の records/eXX と別保管の対応する exam を指定する。calibrate_library.py には examples/e99 と同じ版の exam を指定し、親に controls.json が必要。

[判定・出荷](results.json) ／ [全注文の資源と構成](comparison.json) ／ [主張と根拠の照合](lineage.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。各方式のZIPは提出前の全実行で、G3に保留品や不合格品も含む。

Linux x86-64、libseccomp、Python 3.12.3、SQLite 3.45.1で cpe-e99-v1 を別展開し、ルートで実行する。モデル起動なし。3.14の試験は独立した回帰試験で、SQLite版が違えば実行証跡の一致を要求する検査は拒否する。

```sh
python3 -B studio_evidence.py check examples/e99 records/e99
python3 -B study_freedom.py records/e99 | diff - records/e99/comparison.json
python3 -B audit_lineage.py e99 | diff - records/e99/lineage.json
python3 -B challenge_workspace.py e99 | diff - records/e99/challenges.json
python3 -B study_library.py records/e99 | diff - records/e99/curve.json
python3 -B study_e99_series.py | diff - records/e99/series.json
python3 -B -m unittest discover -s tests
```

公開証跡は制御、設備、独立技術検査と最終票・許可・納品の整合を再生する。意味審査の再照合には check の末尾に別保管の exam ディレクトリを指定する。親に匿名資料・両審査票・封印も必要。再生産は[運転手順](../../docs/studio.md)の e48 を e99 に置換し、新規の隔離作業域で実施する。再推論は別標本とする。切戻しは cpe-e98-v1 と当該台帳を別展開。既存本番への配備は行わない。
