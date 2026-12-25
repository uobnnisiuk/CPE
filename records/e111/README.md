# E111　実生産と検証記録

[事前条件](../../docs/e111-protocol.md) ／ [受注](../../examples/e111/manifest.json) ／ [実測と採否](../../docs/e111.md) ／ [隔離と測定](../../docs/measurement.md)

[自由探索](openlab.zip) ／ [調査の自己選択](steer.zip) ／ [実作業](workshop.json) ／ [照会と消費](inquiries.json) ／ [独立審査](axes.json) ／ [別診断](diagnostic.json) ／ [再判定](diagnostic-votes.json)

[決定・出荷](results.json) ／ [投入資源](comparison.json) ／ [稿別の到達曲線](curve.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。ZIPは判断前の記録。G3には未採用・不合格品を含む。モデルが書いたプログラムを直接実行しない。

Linux x86-64、Python 3.12.3、SQLite 3.45.1、libseccomp で cpe-e111-v1 を別展開。実推論なしで検査できる。3.14 は別の回帰試験。環境が一致しない過去の判定は読み替えない。

```sh
python3 -B studio_evidence.py check examples/e111 records/e111
python3 -B study_freedom.py records/e111 | diff - records/e111/comparison.json
python3 -B study_redesign.py records/e111 | diff - records/e111/curve.json
python3 -B challenge_revision.py e111 | diff - records/e111/challenges.json
python3 -B -m unittest discover -s tests
```

公開検査は運転の再生、独立技術検査、受入票と出荷の整合まで。check の末尾に別保管の exam を指定すると非公開資料を含めて再検証する。親に blind.json、両票、封印が必要。study_workshop.py に e111、study_axes.py に records/e111 と exam の親を渡す。study_inquiries.py は引数なし。cross_e108.py check は公開再生、末尾に別の診断用 cross ディレクトリも指定すると匿名票の照合を含む。診断はE108の原記録が必要で出荷不可。

新規生産は[運転手順](../../docs/studio.md)の e48 を e111 に置換し、新規の隔離作業域で実施。指紋照合済みの E9_Q40 と E4_SERVER を設定する。再推論は別標本。切戻しは cpe-e110-v1 とその台帳を別展開する。本番配備なし。
