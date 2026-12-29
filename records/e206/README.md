# E206　呼出側の継承と依存先の再利用

[事前条件](../../docs/e206-protocol.md) ／ [実測と採否](../../docs/e206.md) ／ [受入](results.json) ／ [対比較](capacity.json) ／ [独立成立の変化](movement.json) ／ [改変検出](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

2注文・2方式・2 seedの8運転をZIPで保持。**正式出荷なし**。生成物を直接実行しない。

* [通常稿と4＋1稿の接続](plans.json)を固定してから[独立成立数](assessment.json)を照合した。[移植案の範囲](ceiling.json)、[判定](ceiling-score.json)、[集計](support.json)も通常運転の選択・受入とは分けた。
* 封印・独立QA後の追加診断は、回転棚の[局所制作の条件](../../docs/e206-diagnostic.md)、[4B推論記録](consumer.json)と[判定](consumer-score.json)、投票の[上流と接続の交差](boundary.json)と[判定](boundary-score.json)。追加作業や研究担当による支援の成功を自律納品に数えない。

Linux x86-64、Python 3.12、libseccomp、全タグのあるクローンで照合する。再生に追加推論は不要。

```sh
python3 -B verify_modeling.py e206
python3 -B study_weave206.py plans | cmp - records/e206/plans.json
python3 -B cross_consumer206.py check records/e206/consumer.json | cmp - records/e206/consumer.json
```

全公開系列は `./verify_e206_series.sh`。権限のある担当は過去分を含む独立記録の親で `python3 -B verify_modeling.py e206 "$EXAMS"` を実行する。別の実運転は[既存手順](../../docs/studio.md)でe48をe206に置換。切戻しは cpe-e205-v1 と元の台帳を別展開。全回帰の環境はE194と共通。標準設備・本番の変更なし。

[1クリックごとの接続](steps.json)と[独立照合](steps-score.json)は、回転棚の呼出しを接続した2稿をさらに支援した事後診断。実運転の判断や製品に反映していない。
