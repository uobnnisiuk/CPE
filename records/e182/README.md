# E182　実生産と検証記録

[事前条件](../../docs/e182-protocol.md) ／ [受注](../../examples/e182/manifest.json) ／ [実測と採否](../../docs/e182.md) ／ [隔離と測定](../../docs/measurement.md)

[設備・初稿・各試行と投入資源](capacity.json) ／ [式の適合と過不足](fidelity.json) ／ [各案の支持・選択・反映](selection.json) ／ [独立直接制作](retry-check.json) ／ [直接制作からの選択](direct-check.json) ／ [再変換の履歴短縮](memory-check.json)

[決定・出荷](results.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。ZIPは判断前の記録。G3には未採用・不合格品を含む。モデルが書いたプログラムを直接実行しない。

Linux x86-64、Python 3.12.3、SQLite 3.45.1、libseccomp で cpe-e182-v1 を別展開。実推論なしで検査できる。3.14 は別の回帰試験。環境が一致しない過去の判定は読み替えない。

```sh
python3 -B studio_evidence.py check examples/e182 records/e182
python3 -B study_candidates182.py records/e182 | diff - records/e182/capacity.json
python3 -B challenge_revision.py e182 | diff - records/e182/challenges.json
python3 -B -m unittest discover -s tests
```

公開検査は運転の再生、独立技術検査、受入票と出荷の整合まで。check の末尾に別保管の exam を指定すると非公開資料を含めて再検証する。親に blind.json、両票、封印が必要。当工程の実装で回帰を実施。 Z3 4.8.12（libz3.so.4）が必要。全タグを保持したクローンで ./verify_e182_series.sh を実行。非公開照合には python3 -B verify_modeling.py e182 "$EXAMS" で e182/exam と審査記録、e182/verify_design.pyを含む親を指定する。

新規生産は[運転手順](../../docs/studio.md)の e48 を e182 に置換し、新規の隔離作業域で実施。指紋照合済みの E9_Q40 と E4_SERVER を設定する。各注文の計時票と運転が確定するごとに保存。中断時は同じコマンドの末尾に --resume を付ければ保存済みの運転を再生確認し次から実行する。未確定の部屋があれば上書きせず停止する。再推論は別標本。封印後の診断は判定を変更しない。再測定では新規の別展開で cross_retry179.py run に出力先と --e182 を与える。その retry.json を同じ別展開の records/e182 に置き、cross_direct182.py run、cross_memory182.py run に別々の出力先を指定する。切戻しは cpe-e181-v1 とその台帳を別展開する。本番配備なし。
