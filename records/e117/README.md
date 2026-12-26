# E117　実生産と検証記録

[事前条件](../../docs/e117-protocol.md) ／ [受注](../../examples/e117/manifest.json) ／ [実測と採否](../../docs/e117.md) ／ [隔離と測定](../../docs/measurement.md)

[実作業](workshop.json) ／ [判断と再制作](production.json) ／ [匿名審査](axes.json) ／ [同一seed診断](diagnostic-votes.json)

[決定・出荷](results.json) ／ [投入資源](comparison.json) ／ [稿別の到達曲線](curve.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。ZIPは判断前の記録。G3には未採用・不合格品を含む。モデルが書いたプログラムを直接実行しない。

Linux x86-64、Python 3.12.3、SQLite 3.45.1、libseccomp で cpe-e117-v1 を別展開。実推論なしで検査できる。3.14 は別の回帰試験。環境が一致しない過去の判定は読み替えない。

```sh
python3 -B studio_evidence.py check examples/e117 records/e117
python3 -B study_freedom.py records/e117 | diff - records/e117/comparison.json
python3 -B study_redesign.py records/e117 | diff - records/e117/curve.json
python3 -B challenge_revision.py e117 | diff - records/e117/challenges.json
python3 -B -m unittest discover -s tests
```

公開検査は運転の再生、独立技術検査、受入票と出荷の整合まで。check の末尾に別保管の exam を指定すると非公開資料を含めて再検証する。親に blind.json、両票、封印が必要。study_workshop.py と study_reinvestment.py に e117、study_axes.py に records/e117 と exam の親を渡す。合同審査時の別保管の親を cross_e117.py check に渡す。全系列は全タグのあるクローンで ./verify_e117_series.sh。回帰記録は同一制御のE114系列で共通。

新規生産は[運転手順](../../docs/studio.md)の e48 を e117 に置換し、新規の隔離作業域で実施。指紋照合済みの E9_Q40 と E4_SERVER を設定する。再推論は別標本。切戻しは cpe-e116-v1 とその台帳を別展開する。本番配備なし。
