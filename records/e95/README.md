# E95　実生産と独立検証

[事前条件](../../docs/e95-protocol.md) ／ [受注](../../examples/e95/manifest.json) ／ [報告](../../docs/e95.md) ／ [入力と隔離](../../docs/measurement.md)

[最終式](recount.zip) ／ [量を選択](align.zip) ／ [各稿と撤回](curve.json) ／ [匿名審査](axes.json) ／ [4期の照合](series.json)

[判定・出荷](results.json) ／ [全注文の資源と構成](comparison.json) ／ [主張と根拠の照合](lineage.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。各方式のZIPは提出前の全実行で、G3に保留品や不合格品も含む。

Linux x86-64、libseccomp、Python 3.12.3、SQLite 3.45.1で cpe-e95-v1 を別展開し、ルートで実行する。モデル起動なし。3.14の試験は独立した回帰試験で、SQLite版が違えば実行証跡の一致を要求する検査は拒否する。

```sh
python3 -B studio_evidence.py check examples/e95 records/e95
python3 -B study_freedom.py records/e95 | diff - records/e95/comparison.json
python3 -B audit_lineage.py e95 | diff - records/e95/lineage.json
python3 -B challenge_workspace.py e95 | diff - records/e95/challenges.json
python3 -B study_pieces.py records/e95 | diff - records/e95/curve.json
python3 -B study_e95_series.py | diff - records/e95/series.json
python3 -B -m unittest discover -s tests
```

公開証跡は制御、設備、独立技術検査と最終票・許可・納品の整合を再生する。意味審査の再照合には check の末尾に別保管の exam ディレクトリを指定する。親に匿名資料・両審査票・封印も必要。再生産は[運転手順](../../docs/studio.md)の e48 を e95 に置換し、新規の隔離作業域で実施する。再推論は別標本とする。切戻しは cpe-e94-v1 と当該台帳を別展開。既存本番への配備は行わない。

ルートの `./verify_e95_series.sh` はE91〜E95を各タグで照合する。実験の一致は series.json の matches_prior_experiment で計算装置の入力・結果も含めて照合する。curve.json の experiment は式を生成した推論のみ。検査経路の校正は `python3 -B calibrate_e91.py examples/e95/KEY.json CONTROLS` で既知 argument にE93、新規 transfer にE95の別保管の controls.json を用いる。
