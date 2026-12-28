# E198　既存の選択肢と追加制作の比較

[事前条件](../../docs/e198-protocol.md) ／ [実測と採否](../../docs/e198.md) ／ [全7組の応答](sessions.json) ／ [隔離実行と適合性](scores.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

[E194](../e194/README.md)の対象と資料なしの入力を再利用。既知診断のみ。記録中の式や手続きには不適合を含み、直接実行しない。Linux x86-64、Python 3.12、libseccomp、全タグを保持したクローンでの再生は次の通り。

```sh
python3 -B cross_action198.py check records/e198/sessions.json | diff - records/e198/sessions.json
python3 -B verify_modeling.py e198
```

公開系列は `./verify_e198_series.sh`。別途保管した独立検査の親を渡す `python3 -B verify_modeling.py e198 "$EXAMS"` は適用結果まで再計算する。実推論・ネットワークは不要。全回帰の環境はE194に同じ。別標本の推論は E9_Q40 と E4_SERVER を設定し、cross_action198.py run に空の保存先を指定。中断時は個票を同じ場所で再生して再開。切戻しは cpe-e197-v1 と当時の台帳を別展開。採択済み製品や本番への変更なし。
