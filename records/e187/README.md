# E187　実生産と検証記録

[事前条件](../../docs/e187-protocol.md) ／ [受注](../../examples/e187/manifest.json) ／ [実測と採否](../../docs/e187.md) ／ [隔離と測定](../../docs/measurement.md)

[設備・初稿・各試行と投入資源](capacity.json) ／ [式の適合と過不足](fidelity.json) ／ [各案の支持・選択・反映](selection.json) ／ [独立直接制作](retry-check.json) ／ [資料別の既知診断](pilot-check.json) ／ [確認関数の利用](space.json) ／ [範囲の独立照合](space-check.json) ／ [拡張範囲での事後診断](boundary-check.json)

[決定・出荷](results.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。ZIPは判断前の記録。G3には未採用・不合格品を含む。モデルが書いたプログラムを直接実行しない。

Linux x86-64、Python 3.12.3、SQLite 3.45.1、libseccomp で cpe-e187-v1 を別展開。実推論なしで検査できる。3.14 は別の回帰試験。環境が一致しない過去の判定は読み替えない。

```sh
python3 -B studio_evidence.py check examples/e187 records/e187
python3 -B study_candidates182.py records/e187 | diff - records/e187/capacity.json
python3 -B challenge_revision.py e187 | diff - records/e187/challenges.json
python3 -B -m unittest discover -s tests
```

公開検査は運転の再生、独立技術検査、受入票と出荷の整合まで。check の末尾に別保管の exam を指定すると非公開資料を含めて再検証する。親に blind.json、両票、封印が必要。全回帰には E8 のオフライン依存環境と LITELLM_LOCAL_MODEL_COST_MAP=True を使用。標準ライブラリのみの実行では任意依存の試験を省く。 Z3 4.8.12（libz3.so.4）が必要。全タグを保持したクローンで ./verify_e187_series.sh を実行。非公開照合には python3 -B verify_modeling.py e187 "$EXAMS" で e187/exam と審査記録、e187/verify_design.py、既知診断用の e186/exam を含む親を指定する。

新規生産は[運転手順](../../docs/studio.md)の e48 を e187 に置換し、新規の隔離作業域で実施。指紋照合済みの E9_Q40 と E4_SERVER を設定する。各注文の計時票と運転が確定するごとに保存。中断時は同じコマンドの末尾に --resume を付ければ保存済みの運転を再生確認し次から実行する。未確定の部屋があれば上書きせず停止する。再推論は別標本。封印後の診断は判定を変更しない。再測定では新規の別展開で cross_retry179.py run に出力先と --e187 を与える。切戻しは cpe-e186-v1 とその台帳を別展開する。本番配備なし。
