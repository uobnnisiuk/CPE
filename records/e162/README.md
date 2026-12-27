# E162　実生産と検証記録

[事前条件](../../docs/e162-protocol.md) ／ [受注](../../examples/e162/manifest.json) ／ [実測と採否](../../docs/e162.md) ／ [隔離と測定](../../docs/measurement.md)

[実作業](workshop.json) ／ [実現方法と現物](realization.json) ／ [実測](intervention.json) ／ [入力と実装の差](pair.json) ／ [維持と喪失](movement.json) ／ [E160事後診断](tiles.json) ／ [集計](series.json)

[決定・出荷](results.json) ／ [投入資源](comparison.json) ／ [稿別の到達曲線](curve.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。ZIPは判断前の記録。G3には未採用・不合格品を含む。モデルが書いたプログラムを直接実行しない。

Linux x86-64、Python 3.12.3、SQLite 3.45.1、libseccomp で cpe-e162-v1 を別展開。実推論なしで検査できる。3.14 は別の回帰試験。環境が一致しない過去の判定は読み替えない。

```sh
python3 -B studio_evidence.py check examples/e162 records/e162
python3 -B study_freedom.py records/e162 | diff - records/e162/comparison.json
python3 -B study_redesign.py records/e162 | diff - records/e162/curve.json
python3 -B challenge_revision.py e162 | diff - records/e162/challenges.json
python3 -B -m unittest discover -s tests
```

公開検査は運転の再生、独立技術検査、受入票と出荷の整合まで。check の末尾に別保管の exam を指定すると非公開資料を含めて再検証する。親に blind.json、両票、封印が必要。当工程の実装で回帰を実施。 Z3 4.8.12（libz3.so.4）が必要。全タグを保持したクローンで ./verify_e162_series.sh を実行。非公開照合には python3 -B verify_modeling.py e162 "$EXAMS" で e162/exam と審査記録を含む親を指定する。

新規生産は[運転手順](../../docs/studio.md)の e48 を e162 に置換し、新規の隔離作業域で実施。指紋照合済みの E9_Q40 と E4_SERVER を設定する。再推論は別標本。切戻しは cpe-e161-v1 とその台帳を別展開する。本番配備なし。
