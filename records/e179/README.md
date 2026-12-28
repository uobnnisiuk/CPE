# E179　実生産と検証記録

[事前条件](../../docs/e179-protocol.md) ／ [受注](../../examples/e179/manifest.json) ／ [実測と採否](../../docs/e179.md) ／ [隔離と測定](../../docs/measurement.md)

[設備・初稿・各試行と投入資源](capacity.json) ／ [解釈・制約・設備回復](formula.json) ／ [両方向の包含と共通解](fidelity.json) ／ [参考対照](positive.json)

封印後の診断は [契約外の式](contract.json)、[最後の選択](menu.json)と[判定](menu-check.json)、[失敗記録の交換](history.json)と[判定](history-check.json)、[独立再試行](retry.json)と[判定](retry-check.json)。追加の出荷はない。各診断は cross_menu179.py、cross_history179.py、cross_retry179.py の run と新規ディレクトリで別標本を作れる。

[決定・出荷](results.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。ZIPは判断前の記録。G3には未採用・不合格品を含む。モデルが書いたプログラムを直接実行しない。

Linux x86-64、Python 3.12.3、SQLite 3.45.1、libseccomp で cpe-e179-v1 を別展開。実推論なしで検査できる。3.14 は別の回帰試験。環境が一致しない過去の判定は読み替えない。

```sh
python3 -B studio_evidence.py check examples/e179 records/e179
python3 -B study_capacity179.py records/e179 | diff - records/e179/capacity.json
python3 -B study_formula179.py records/e179 | diff - records/e179/formula.json
python3 -B challenge_revision.py e179 | diff - records/e179/challenges.json
python3 -B -m unittest discover -s tests
```

公開検査は運転の再生、独立技術検査、受入票と出荷の整合まで。check の末尾に別保管の exam を指定すると非公開資料を含めて再検証する。親に blind.json、両票、封印が必要。当工程の実装で回帰を実施。 Z3 4.8.12（libz3.so.4）が必要。全タグを保持したクローンで ./verify_e179_series.sh を実行。非公開照合には python3 -B verify_modeling.py e179 "$EXAMS" で e179/exam と審査記録、e179/positive と e179/verify_design.pyを含む親を指定する。

新規生産は[運転手順](../../docs/studio.md)の e48 を e179 に置換し、新規の隔離作業域で実施。指紋照合済みの E9_Q40、E176_8、E176_14 と E4_SERVER を設定する。各注文の計時票と運転が確定するごとに保存。中断時は同じコマンドの末尾に --resume を付ければ保存済みの運転を再生確認し次から実行する。未確定の部屋があれば上書きせず停止する。再推論は別標本。切戻しは cpe-e178-v1 とその台帳を別展開する。本番配備なし。
