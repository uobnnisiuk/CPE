# E214　既知の相違入力と保留の検証

[条件](../../docs/e214-protocol.md) ／ [解釈と費用](../../docs/e214.md) ／ [応答と候補反映](expect.json) ／ [応答固定後の照合](expect-score.json)

生産コードと試験はE213と同一。[Python 3.12](python312.txt) と [3.14](python314.txt) はE212から継承した各1,074件。新しい独立運転・納品はない。公開再生は全タグを持つクローン、Linux x86-64、Python 3.12、libseccompで行う。

```sh
python3 -B verify_modeling.py e214
git diff --exit-code cpe-e213-v1 cpe-e214-v1 -- cpe tests bench_studio.py studio_evidence.py exam_studio.py
python3 -B cross_expect214.py check records/e214/expect.json | cmp - records/e214/expect.json
```

過去版を含める場合は `./verify_e214_series.sh`。独立検査保有者は `python3 -B verify_modeling.py e214 "$EXAMS"`。別の再推論はE176の既設4B・14Bと同じ設定で `python3 -B cross_expect214.py run "$NEW"` に空の出力先を渡す。未検査コードの直接実行や検査の生産への返却はしない。切戻しは cpe-e213-v1 と対応する記録を別展開。
