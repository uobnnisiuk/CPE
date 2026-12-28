# E176　実生産と検証記録

[事前条件](../../docs/e176-protocol.md) ／ [受注](../../examples/e176/manifest.json) ／ [実測と採否](../../docs/e176.md) ／ [隔離と測定](../../docs/measurement.md)

[設備・初稿・各試行と投入資源](capacity.json) ／ [各稿の独立成立](movement.json) ／ [実行範囲](execution.json) ／ [既知例の段階支援](support.json) ／ [支援後の独立集計](support-check.json) ／ [境界](rounding.json) ／ [文章判断](contract.json)

[決定・出荷](results.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。ZIPは判断前の記録。G3には未採用・不合格品を含む。モデルが書いたプログラムを直接実行しない。

Linux x86-64、Python 3.12.3、SQLite 3.45.1、libseccomp で cpe-e176-v1 を別展開。実推論なしで検査できる。3.14 は別の回帰試験。環境が一致しない過去の判定は読み替えない。

```sh
python3 -B studio_evidence.py check examples/e176 records/e176
python3 -B study_capacity176.py records/e176 | diff - records/e176/capacity.json
python3 -B challenge_revision.py e176 | diff - records/e176/challenges.json
python3 -B -m unittest discover -s tests
```

公開検査は運転の再生、独立技術検査、受入票と出荷の整合まで。check の末尾に別保管の exam を指定すると非公開資料を含めて再検証する。親に blind.json、両票、封印が必要。当工程の実装で回帰を実施。 Z3 4.8.12（libz3.so.4）が必要。全タグを保持したクローンで ./verify_e176_series.sh を実行。非公開照合には python3 -B verify_modeling.py e176 "$EXAMS" で e176/exam と審査記録、支援診断用の e174/examを含む親を指定する。

新規生産は[運転手順](../../docs/studio.md)の e48 を e176 に置換し、新規の隔離作業域で実施。指紋照合済みの E9_Q40、E176_8、E176_14 と E4_SERVER を設定する。各注文の計時票と運転が確定するごとに保存。中断時は同じコマンドの末尾に --resume を付ければ保存済みの運転を再生確認し次から実行する。未確定の部屋があれば上書きせず停止する。再推論は別標本。切戻しは cpe-e175-v1 とその台帳を別展開する。本番配備なし。
