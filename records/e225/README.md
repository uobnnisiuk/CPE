# E225　対照の残し方と再生

[条件と決定時点](../../docs/e225-protocol.md) ／ [分析・費用・採否](../../docs/e225.md)

* [検査の実測を渡す追加2推論](witness.json) と [独立集計](witness-score.json)。E224の元の局所修正と同じ開始条件に限定した。
* [既知2注文の実運転と再生](known.json) と [E222の独立集計](known-score.json)。events はE222で実際に動かした2運転の設備記録。preserved はE224で同じ発注になった場合の再生。採点不能は null。既知例での独立検査との照合であり、新たに出荷した製品はない。
* [二稿の観測を渡さない追加2推論](withdraw.json) と [独立集計](withdraw-score.json)。[保持規則を通した再生](retention.json) と [その独立集計](retention-score.json)。
* 鉄道模型の追加診断は24fdbbf、E222実運転はbb9ec8fから実施。cf42317で任意合成の連鎖的な契約回復を防ぐ条件と回帰試験を追加。該当する合成は発生せず、同じ記録を確定版で再生してG3の版、全設備操作の集計、採点対象の一致を確認した。回帰の全記録は [Python 3.12](python312.txt) と [3.14](python314.txt)。

全タグを持つLinux x86-64、Python 3.12、libseccomp環境で次を実行する。新規推論は行わない。推論記録は既存の隔離設備内でのみ検査する。

```sh
python3 -B verify_modeling.py e225
git diff --exit-code cf42317 cpe-e225-v1 -- cpe tests
```

独立検査を持つ場合は `python3 -B verify_modeling.py e225 "$EXAMS"` でE222・E224の非公開照合を行う。全系列は `./verify_e225_series.sh`。切戻しは cpe-e224-v1 を別途展開し当時の記録を使う。実運転を再取得する場合は E4_SERVER・E9_Q40 を定め、`cpe.studio.runtime.produce` に新規ディレクトリ、examples/e222/q1.jsonのバイト列、baseallocatea または baseallocateb を渡す。追加推論は `cross_witness225.py run` と `cross_slot225.py run e225` に別々の新規出力先を指定する。
