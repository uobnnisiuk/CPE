# E100　実生産と検証記録

[事前条件](../../docs/e100-protocol.md) ／ [受注](../../examples/e100/manifest.json) ／ [実測と採否](../../docs/e100.md) ／ [隔離と測定](../../docs/measurement.md)

[通常Agent](roam.zip) ／ [設計の再考](rederive.zip) ／ [匿名審査](axes.json)。全15稿未達。

[決定・出荷](results.json) ／ [投入資源](comparison.json) ／ [稿別の到達曲線](curve.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。ZIPは判断前の記録。G3には未採用・不合格品を含む。モデルが書いたプログラムを直接実行しない。

Linux x86-64、Python 3.12.3、SQLite 3.45.1、libseccomp で cpe-e100-v1 を別展開。実推論なしで検査できる。3.14 は別の回帰試験。環境が一致しない過去の判定は読み替えない。

```sh
python3 -B studio_evidence.py check examples/e100 records/e100
python3 -B study_freedom.py records/e100 | diff - records/e100/comparison.json
python3 -B study_redesign.py records/e100 | diff - records/e100/curve.json
python3 -B challenge_revision.py e100 | diff - records/e100/challenges.json
python3 -B -m unittest discover -s tests
```

公開検査は運転の再生、独立技術検査、受入票と出荷の整合まで。check の末尾に別保管の exam を指定すると非公開資料を含めて再検証する。親に blind.json、両票、封印が必要。study_axes.py には records/e100 と両審査の軸票を含む exam の親を指定する。

新規生産は[運転手順](../../docs/studio.md)の e48 を e100 に置換し、新規の隔離作業域で実施。指紋照合済みの E9_Q40 と E4_SERVER を設定する。再推論は別標本。切戻しは cpe-e99-v2 とその台帳を別展開する。本番配備なし。
