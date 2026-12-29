# E200　2方式、3注文、2 seed

[条件](../../docs/e200-protocol.md) ／ [判断](../../docs/e200.md) ／ [正式判定](results.json) ／ [納品記録](products/) ／ [集計](capacity.json) ／ [独立成立の推移](movement.json) ／ [観測除外](omitted.json) ／ [既知診断](../../docs/e200-known.md) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

全12運転を四つのZIPに保存。失敗した稿を含む。生成されたソースを直接実行しない。全タグを含むクローン、Linux x86-64、Python 3.12、libseccompで当時の版からオフライン再生する。

```sh
python3 -B verify_modeling.py e200
python3 -B study_fold200.py records/e200 | cmp - records/e200/capacity.json
```

`./verify_e200_series.sh` で公開系列を再生する。権限のある独立担当はE193・E196・E200の独立資料の親を `python3 -B verify_modeling.py e200 "$EXAMS"` に指定。新たな実運転は[E196と同じ手順](../e196/README.md)で e200 を使用。追加診断は全運転を封印し集計した別コピーで cross_unseen200.py run に新しい保存先を指定。切戻しは cpe-e199-v1 と対応する台帳を別展開。本番変更なし。
