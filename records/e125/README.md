# E125　実生産と検証記録

[事前条件](../../docs/e125-protocol.md) ／ [受注](../../examples/e125/manifest.json) ／ [実測と採否](../../docs/e125.md) ／ [隔離と測定](../../docs/measurement.md)

[実作業](workshop.json) ／ [設備と転送](modeling.json) ／ [匿名審査](axes.json) ／ [別枠の応答](matched.json) ／ [診断判定](matched-votes.json) ／ [列の事後照合](columns.json) ／ [E124の再計測](e124-columns.json) ／ [初出31件の再集計](history.json)

[決定・出荷](results.json) ／ [投入資源](comparison.json) ／ [稿別の到達曲線](curve.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。ZIPは判断前の記録。G3には未採用・不合格品を含む。モデルが書いたプログラムを直接実行しない。

Linux x86-64、Python 3.12.3、SQLite 3.45.1、libseccomp で cpe-e125-v1 を別展開。実推論なしで検査できる。3.14 は別の回帰試験。環境が一致しない過去の判定は読み替えない。

```sh
python3 -B studio_evidence.py check examples/e125 records/e125
python3 -B study_freedom.py records/e125 | diff - records/e125/comparison.json
python3 -B study_redesign.py records/e125 | diff - records/e125/curve.json
python3 -B challenge_revision.py e125 | diff - records/e125/challenges.json
python3 -B -m unittest discover -s tests
```

公開検査は運転の再生、独立技術検査、受入票と出荷の整合まで。check の末尾に別保管の exam を指定すると非公開資料を含めて再検証する。親に blind.json、両票、封印が必要。E125・126共通の生産実装で回帰を実施。[指定版](../../requirements-e125.txt)の wheel を入手し E125_SQLGLOT にそのファイルの絶対パスを指定すれば、SQLGlot による列の事後解析も再検証する。全タグを保持したクローンで ./verify_e125_series.sh を実行。非公開照合には python3 -B verify_modeling.py e125 "$EXAMS" で e125/exam と合同審査の panel を含む親を指定する。

新規生産は[運転手順](../../docs/studio.md)の e48 を e125 に置換し、新規の隔離作業域で実施。指紋照合済みの E9_Q40 と E4_SERVER を設定する。再推論は別標本。切戻しは cpe-e124-v1 とその台帳を別展開する。本番配備なし。
