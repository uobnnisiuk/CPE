# E222　リサイクル施設の読取り履歴と区間報告

[運転の固定条件と訂正](../../docs/e222-protocol.md) ／ [事後比較を決めた時点](../../docs/e222-follow.md) ／ [結果と判断](../../docs/e222.md)

* [開始条件](campaign.json) と同階層の8 ZIPを照合する。[受入](results.json)、[対照](calibration.json)、[変更検出](challenges.json)、[費用と工程](capacity.json)、[独立評価の推移](movement.json)。正式納品はない。未観測は null。
* [既存処理で検査可能にした稿](reach.json) と [独立再評価](reach-score.json)。[同じseedからの情報除去](pairs.json) と [再評価](pairs-score.json) は対象がなく空の辞書。
* [検査を先行した比較](early.json) と [再評価](early-score.json)。[検査案の移植・反例の有無](bind.json) と [再評価](bind-score.json)。これらは診断で、実生産の出荷や納品数に算入しない。
* [区切りと集計の選択、16稿の公開実行](partition.json) と [4案の独立再評価](partition-score.json)。固定順の先頭の診断品は partition.json の products[0].implementation。通常の出荷物と区別する。
* [Python 3.12](python312.txt)・[3.14](python314.txt) 各1,110件。生産実装と試験はE221から変えず結果を引き継ぐ。分析・採点・診断の再生は本版で別途確認する。

候補と検査の生成物は隔離設備でのみ実行。全タグを保持する Linux x86-64、Python 3.12、libseccomp のクローンで公開再生にモデルは不要。

```sh
python3 -B verify_modeling.py e222
git diff --exit-code dadc4cb cpe-e222-v1 -- cpe tests examples/e222 bench_studio.py studio_evidence.py exam_studio.py docs/e222-protocol.md
git diff --exit-code cpe-e221-v1 cpe-e222-v1 -- cpe tests
```

全系列は `./verify_e222_series.sh`。独立検査保有者は `python3 -B verify_modeling.py e222 "$EXAMS"`。新たな運転には E4_SERVER と E9_Q40、未使用の保存先を用意し `python3 -B bench_studio.py examples/e222 "$NEW"`。切戻しは cpe-e221-v1 と当時の記録を別展開する。
