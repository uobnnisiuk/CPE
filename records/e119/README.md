# E119　実生産と検証記録

[事前条件](../../docs/e119-protocol.md) ／ [受注](../../examples/e119/manifest.json) ／ [実測と採否](../../docs/e119.md) ／ [隔離と測定](../../docs/measurement.md)

[実作業](workshop.json) ／ [判断と再制作](production.json) ／ [匿名審査](axes.json) ／ [系列集計](series.json)

[決定・出荷](results.json) ／ [投入資源](comparison.json) ／ [稿別の到達曲線](curve.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。ZIPは判断前の記録。G3には未採用・不合格品を含む。モデルが書いたプログラムを直接実行しない。

Linux x86-64、Python 3.12.3、SQLite 3.45.1、libseccomp で cpe-e119-v1 を別展開。実推論なしで検査できる。3.14 は別の回帰試験。環境が一致しない過去の判定は読み替えない。

```sh
python3 -B studio_evidence.py check examples/e119 records/e119
python3 -B study_freedom.py records/e119 | diff - records/e119/comparison.json
python3 -B study_redesign.py records/e119 | diff - records/e119/curve.json
python3 -B challenge_revision.py e119 | diff - records/e119/challenges.json
python3 -B -m unittest discover -s tests
```

公開検査は運転の再生、独立技術検査、受入票と出荷の整合まで。check の末尾に別保管の exam を指定すると非公開資料を含めて再検証する。親に blind.json、両票、封印が必要。study_workshop.py と study_reinvestment.py に e119、study_axes.py に records/e119 と exam の親を渡す。全系列は全タグのあるクローンで ./verify_e119_series.sh。回帰記録は同一制御のE118系列で共通。

新規生産は[運転手順](../../docs/studio.md)の e48 を e119 に置換し、新規の隔離作業域で実施。指紋照合済みの E9_Q40 と E4_SERVER を設定する。再推論は別標本。切戻しは cpe-e118-v1 とその台帳を別展開する。本番配備なし。

### v2 の復元診断

[E116の厳密照合が停止した経緯](../../docs/e119.md) ／ [別測定](e116-replay.json)。cpe-e119-v2 で次を実行する。初稿は停止しないコードを含む。元の隔離検査器を経由すること。診断は出荷証明にならない。

```sh
python3 -B diagnose_e116.py
python3 -B diagnose_e116.py "$RESTORED/e116/exam"
```

引数なしは先頭の公開例での別測定のみ。引数ありは非公開試験を含む全稿の各3回の測定も行い、元の判定と異なる場合は終了値1。出荷判定を再計算して置き換えない。時刻や停止形態は変動し得る。元の検証には cpe-e116-v1 とその審査資料を用いる。
