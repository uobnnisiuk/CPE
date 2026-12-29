# E199　状態モデルの二つの接続方法

[設計と実測](../../docs/e199.md) ／ [前半](sessions.json) ／ [後半](fixed.json) ／ [支援対照](support.json) ／ [前半の独立集計](scores.json) ／ [後半の独立集計](bound.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

既知診断のみ。生成コードには不適合を含む。直接実行しない。Linux x86-64、Python 3.12、libseccomp、全タグを含むクローンで再生する。

```sh
python3 -B verify_modeling.py e199
python3 -B cross_fold199.py check-bound records/e199/fixed.json | cmp - records/e199/fixed.json
```

公開系列は `./verify_e199_series.sh`。独立担当は `python3 -B verify_modeling.py e199 "$EXAMS"` でE193、E196の封印検査から集計を再計算できる。オフライン再生はモデル不要。別の実測はE198同様の E9_Q40 と E4_SERVER の下で cross_fold199.py run と run-bound に別々の新規保存先を渡す。中断時は同じ場所の個票から再開。既存運転や出荷に変更なし。切戻しは cpe-e198-v1 と元の記録を別展開する。
