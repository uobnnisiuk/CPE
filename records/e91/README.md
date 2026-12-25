# E91　実生産と独立検証

[事前条件](../../docs/e91-protocol.md) ／ [受注](../../examples/e91/manifest.json) ／ [報告](../../docs/e91.md) ／ [入力と隔離](../../docs/measurement.md)

[対照](outline.zip) ／ [提案](relate.zip) ／ [正式納品](products/relate/writing/runs/dispatch/article.txt) ／ [試行曲線](curve.json) ／ [審査者間一致](axes.json) ／ [共通の開始状態と全16運転](reach.json) ／ [事後のseed交差診断](cross.json)

[判定・出荷](results.json) ／ [全注文の資源と構成](comparison.json) ／ [主張と根拠の照合](lineage.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。各方式のZIPは提出前の全実行で、G3に保留品や不合格品も含む。

Linux x86-64、libseccomp、Python 3.12.3、SQLite 3.45.1で cpe-e91-v1 を別展開し、ルートで実行する。モデル起動なし。3.14の試験は独立した回帰試験で、SQLite版が違えば実行証跡の一致を要求する検査は拒否する。

```sh
python3 -B studio_evidence.py check examples/e91 records/e91
python3 -B study_freedom.py records/e91 | diff - records/e91/comparison.json
python3 -B audit_lineage.py e91 | diff - records/e91/lineage.json
python3 -B challenge_workspace.py e91 | diff - records/e91/challenges.json
python3 -B study_pieces.py records/e91 | diff - records/e91/curve.json
python3 -B study_e91.py | diff - records/e91/reach.json
python3 -B cross_e91.py
python3 -B -m unittest discover -s tests
```

公開証跡は制御、設備、独立技術検査と最終票・許可・納品の整合を再生する。意味審査の再照合には check の末尾に別保管の exam ディレクトリを指定する。親に匿名資料・両審査票・封印も必要。再生産は[運転手順](../../docs/studio.md)の e48 を e91 に置換し、新規の隔離作業域で実施する。再推論は別標本とする。切戻しは cpe-e90-v1 と当該台帳を別展開。既存本番への配備は行わない。

全期間の公開検証は Git タグを取得した作業コピーで `./verify_e91_series.sh` を実行する。E87からE91まで、生成時の版で台帳と集計を再生する。採点用資料はリポジトリに含めない。別保管の非公開資料での再照合には、各版で check に対応する exam ディレクトリを指定し、study_axes.py に該当する records ディレクトリと exam の親を渡す。

E91の校正は `python3 -B calibrate_e91.py examples/e91/writing.json "$PRIVATE/e91/controls.json" | diff - examples/e91/calibration.json` を使う。対照・提案の正式な再生産には校正用例を渡さない。事後の交差試験を新たに実行する場合は別展開し、保存した cross.json を作業域外へ移して、研究用ローカル設備を指定した上で `python3 -B cross_e91.py run`。この試験に採点・出荷権限はない。
