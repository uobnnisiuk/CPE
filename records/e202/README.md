# E202　イベント別の記録

[事前条件・追加の診断条件](../../docs/e202-protocol.md) ／ [採否](../../docs/e202.md) ／ [原判定](results.json) ／ [対比較](capacity.json) ／ [成立の変化](movement.json) ／ [既知診断](history.json) ／ [見出し](lines.json) ／ [行配列](arrays.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

未使用2注文・2方式・2 seed、全8運転の記録をZIPに保持。製品出荷はない。不成立のソースを含み、直接実行しない。Linux x86-64、Python 3.12、libseccomp、全タグを保持したクローンで再生する。

```sh
python3 -B verify_modeling.py e202
python3 -B study_emission202.py records/e202 | cmp - records/e202/capacity.json
```

全公開系列は `./verify_e202_series.sh`。権限を持つ担当はE200・E202の独立記録を含む親で `python3 -B verify_modeling.py e202 "$EXAMS"` を実行し、既知診断と両形式の再検査まで照合する。オフライン再生にCADやモデルは不要。全回帰の環境はE194と共通。

別の実運転は[既存手順](../../docs/studio.md)でe48の代わりにe202を指定。版を固定した E9_Q40 と E4_SERVER を用いる。追加診断は別コピーで全運転封印後、cross_lines202.py の run と run-array に各別の新規記録先を指定し、中断時には固定済み個票から再開する。切戻しは cpe-e201-v1 と元の台帳を別展開。標準設備と本番に変更なし。
