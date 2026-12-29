# E203　出力列の受渡しと関数の再利用

[事前条件](../../docs/e203-protocol.md) ／ [採否と系列の集計](../../docs/e203.md) ／ [判定](results.json) ／ [対比較](capacity.json) ／ [独立成立の変化](movement.json) ／ [封印後の再訪診断](repetition.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

未使用2注文・2方式・2 seed、全8運転の記録をZIPで保持。倉庫クレーンの出荷物は [unit 71](products/baseunita/q1/runs/dispatch/)、[unit 83](products/baseunitb/q1/runs/dispatch/)、[pool 71](products/basepoola/q1/runs/dispatch/)。不成立のソースを含むので直接実行しない。再訪診断は全運転と独立検査が完了してから公開注文を使って作成した。受入、再選定、出荷に使わない。

Linux x86-64、Python 3.12、libseccomp、全タグを保持したクローンで記録を照合する。

```sh
python3 -B verify_modeling.py e203
python3 -B study_repetition203.py | cmp - records/e203/repetition.json
```

全公開系列は `./verify_e203_series.sh`。権限を持つ担当は独立記録を収める親を指定して `python3 -B verify_modeling.py e203 "$EXAMS"` を実行し、校正と全稿を確認する。オフライン再生にCADやモデルは不要。全回帰の環境はE194と共通。

別の実運転には[既存手順](../../docs/studio.md)でe48の代わりにe203を指定し、版を固定した E9_Q40 と E4_SERVER を利用する。切戻しは cpe-e202-v1 と元の台帳を別展開。標準設備と本番に変更なし。
