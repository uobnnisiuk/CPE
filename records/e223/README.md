# E223　発注方法と初手の診断

[事前条件と追試](../../docs/e223-protocol.md) ／ [結果と採否](../../docs/e223.md)

* [直接制作](direct.json)の4推論と[独立再評価](direct-score.json)を、[E222の検査](../e222/early.json)と[その独立再評価](../e222/early-score.json)に対応付けた。[同じ入力での不一致](disagreement.json)は集計だけを記録。
* [初手の移動](start.json)と[再評価](start-score.json)。[同じ応答を使う工程の比較](prefix.json)は既存の応答だけを組み直した。新たな出荷記録ではない。再現した実物は[E222の組立記録](../e222/partition.json)の products[0]。
* 回帰試験 [Python 3.12](python312.txt) と [3.14](python314.txt)。生産実装・試験は 53b539d から変更なし。初回は任意依存のない環境のため途中で停止し、既設の依存物がある両環境で最初から実施した。

全タグを保持する Linux x86-64 と Python 3.12、libseccomp を使用。検査案も製品も既設の隔離設備で扱う。公開再生に推論設備は不要。

```sh
python3 -B verify_modeling.py e223
git diff --exit-code 53b539d cpe-e223-v1 -- cpe tests bench_studio.py studio_evidence.py exam_studio.py docs/e223-protocol.md
```

全系列は `./verify_e223_series.sh`。独立検査の保有者は `python3 -B verify_modeling.py e223 "$EXAMS"` でE222の検査を照合する。再推論は E4_SERVER と E9_Q40 を指定し新規の作業場所で `python3 -B cross_part223.py run "$NEW"`、`python3 -B cross_start223.py run "$NEW/start.json"`。切戻しは cpe-e222-v1 とその記録を別に展開する。
