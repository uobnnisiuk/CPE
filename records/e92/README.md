# E92　実生産と独立検証

[事前条件](../../docs/e92-protocol.md) ／ [受注](../../examples/e92/manifest.json) ／ [報告](../../docs/e92.md) ／ [入力と隔離](../../docs/measurement.md)

[一括](module.zip) ／ [共有](common.zip) ／ [撤回](retire.zip) ／ [工程・累積判定](curve.json) ／ [部品単独の合否](units.json)

[判定・出荷](results.json) ／ [全注文の資源と構成](comparison.json) ／ [主張と根拠の照合](lineage.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。各方式のZIPは提出前の全実行で、G3に保留品や不合格品も含む。

Linux x86-64、libseccomp、Python 3.12.3、SQLite 3.45.1で cpe-e92-v1 を別展開し、ルートで実行する。モデル起動なし。3.14の試験は独立した回帰試験で、SQLite版が違えば実行証跡の一致を要求する検査は拒否する。

```sh
python3 -B studio_evidence.py check examples/e92 records/e92
python3 -B study_freedom.py records/e92 | diff - records/e92/comparison.json
python3 -B audit_lineage.py e92 | diff - records/e92/lineage.json
python3 -B challenge_workspace.py e92 | diff - records/e92/challenges.json
python3 -B study_library.py records/e92 | diff - records/e92/curve.json
python3 -B -m unittest discover -s tests
```

公開証跡は制御、設備、独立技術検査と最終票・許可・納品の整合を再生する。意味審査の再照合には check の末尾に別保管の exam ディレクトリを指定する。親に匿名資料・両審査票・封印も必要。再生産は[運転手順](../../docs/studio.md)の e48 を e92 に置換し、新規の隔離作業域で実施する。再推論は別標本とする。切戻しは cpe-e91-v1 と当該台帳を別展開。既存本番への配備は行わない。

この回はプログラムの隔離実行で独立受入を行う。意味審査への付議はゼロ、空の票・評価軸は共通書式用。非公開の注文別検査と校正実装を復元後、exam のパスを引数に `python3 -B calibrate_library.py examples/e92 PATH` と `python3 -B study_units.py records/e92 PATH` を実行し、それぞれ examples/e92/calibration.json、records/e92/units.json と比較する。
