# E96　実生産と独立検証

[事前条件](../../docs/e96-protocol.md) ／ [受注](../../examples/e96/manifest.json) ／ [報告](../../docs/e96.md) ／ [入力と隔離](../../docs/measurement.md)

[共有](common.zip) ／ [再診断](relink.zip) ／ [再構成と版ごとの到達](curve.json) ／ [部品判定](units.json) ／ [5期の照合](series.json)

[判定・出荷](results.json) ／ [全注文の資源と構成](comparison.json) ／ [主張と根拠の照合](lineage.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。各方式のZIPは提出前の全実行で、G3に保留品や不合格品も含む。

Linux x86-64、libseccomp、Python 3.12.3、SQLite 3.45.1で cpe-e96-v1 を別展開し、ルートで実行する。モデル起動なし。3.14の試験は独立した回帰試験で、SQLite版が違えば実行証跡の一致を要求する検査は拒否する。

```sh
python3 -B studio_evidence.py check examples/e96 records/e96
python3 -B study_freedom.py records/e96 | diff - records/e96/comparison.json
python3 -B audit_lineage.py e96 | diff - records/e96/lineage.json
python3 -B challenge_workspace.py e96 | diff - records/e96/challenges.json
python3 -B study_library.py records/e96 | diff - records/e96/curve.json
python3 -B study_e95_series.py 96 | diff - records/e96/series.json
python3 -B -m unittest discover -s tests
```

公開証跡は制御、設備、独立技術検査と最終票・許可・納品の整合を再生する。意味審査の再照合には check の末尾に別保管の exam ディレクトリを指定する。親に匿名資料・両審査票・封印も必要。再生産は[運転手順](../../docs/studio.md)の e48 を e96 に置換し、新規の隔離作業域で実施する。再推論は別標本とする。切戻しは cpe-e95-v1 と当該台帳を別展開。既存本番への配備は行わない。

コード検査につき匿名票は空。非公開の校正・個別検査は[E92と同じ手順](../e92/README.md)で e92 を e96 に置換。E91〜E96の各タグを取得したリポジトリで `./verify_e96_series.sh` を実行すると、その時点の実装で公開証跡を再検証する。再実験には各タグに対応する注文とベンチの設定を使用し、旧台帳を上書きしない。E92以前へ戻すときは各タグで作業領域を分け、執筆資料の文字制約の相違に注意する。
