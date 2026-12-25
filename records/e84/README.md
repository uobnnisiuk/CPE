# E84　実生産と独立検証

[事前条件](../../docs/e84-protocol.md) ／ [受注](../../examples/e84/manifest.json) ／ [報告](../../docs/e84.md) ／ [入力と隔離](../../docs/measurement.md)

[拡大対照](spacious.zip) ／ [部分制作](pieces.zip) ／ [累積曲線と各稿](curve.json) ／ [診断票](e84-axes.json) ／ [E83診断票](e83-axes.json) ／ [対照入り再審査](panel.json)

[判定・出荷](results.json) ／ [全注文の資源と構成](comparison.json) ／ [主張と根拠の照合](lineage.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。各方式のZIPは提出前の全実行で、G3に保留品や不合格品も含む。

Linux x86-64、libseccomp、Python 3.12.3、SQLite 3.45.1で cpe-e84-v1 を別展開し、ルートで実行する。モデル起動なし。3.14の試験は独立した回帰試験で、SQLite版が違えば実行証跡の一致を要求する検査は拒否する。

```sh
python3 -B studio_evidence.py check examples/e84 records/e84
python3 -B study_freedom.py records/e84 | diff - records/e84/comparison.json
python3 -B audit_lineage.py e84 | diff - records/e84/lineage.json
python3 -B challenge_workspace.py e84 | diff - records/e84/challenges.json
python3 -B study_pieces.py | diff - records/e84/curve.json
python3 -B -m unittest discover -s tests
```

公開証跡は制御、設備、独立技術検査と最終票・許可・納品の整合を再生する。意味審査の再照合には check の末尾に別保管の exam ディレクトリを指定する。親に匿名資料・両審査票・封印も必要。再生産は[運転手順](../../docs/studio.md)の e48 を e84 に置換し、新規の隔離作業域で実施する。再推論は別標本とする。切戻しは cpe-e83-v1 と当該台帳を別展開。既存本番への配備は行わない。

E83とE84の審査別保管域を展開した場合は `python3 -B study_axes.py records/e84 private/e84` と E83 の同コマンド、および `python3 -B study_panel.py private/e83` で各診断を照合できる。合否と診断のハッシュは別に管理する。正負対照・採点資料・非公開の個別コメントを公開しない。過去版ごとの照合は [verify_e84_series.sh](../../verify_e84_series.sh) を参照。
