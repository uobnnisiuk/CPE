# E195　既知の不足に対する選定

[事前条件](../../docs/e195-protocol.md) ／ [実測と採否](../../docs/e195.md) ／ [21回の選定](selection.json) ／ [7組×5条件の照合](impact.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

Linux x86-64、Python 3.12、SQLite 3.45.1（FTS5）、libseccomp。cpe-e195-v1を別展開。保存された推論の再生と選定は次で確認する。推論やネットワーク不要。課題と応答は既知診断専用。生成コードは直接実行しない。

```sh
python3 -B cross_need195.py check records/e195/selection.json | diff - records/e195/selection.json
python3 -B verify_modeling.py e195
```

別保管の検査の親を指定した `python3 -B verify_modeling.py e195 "$EXAMS"` は過去の検査と処理結果まで再照合する。全タグの公開検証は `./verify_e195_series.sh`。全回帰の環境は[E194](../e194/README.md)に同じ。別標本を実測するときだけ標準設備の E9_Q40 と E4_SERVER、空の記録先を用いて cross_need195.py run を実行。切戻しは cpe-e194-v1 と対応台帳を別展開。標準運転と出荷への変更なし。
