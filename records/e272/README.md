# E272　契約回復後の作業対象の比較

[事前条件](../../docs/e272-protocol.md) ／ [既存事例と重複](../../docs/e272-history.md) ／ [結果と採否](../../docs/e272.md)

* 19d1da14 で生産側、比較条件と[過去の適用機会](margin.json)を固定。051968f4 で比較集計を固定した。標準4B、区分A。各ラベルは期・注文・従来の方式と開始。a は71、b は83。
* [先頭からの3運転](live.json)と[比較36件](use.json)は e8441acd で固定後、[独立採点](use-score.json)。common は一致した先行発注・応答の数。source は作業素材の選択、linked は局所変更後の実物との照合、added と lost は素材比。残る33運転は同一記録の再演。既知の比較で出荷なし。
* [適用範囲外の追加4推論](other.json)も同じ版で固定し[独立採点](other-score.json)。選定は既存の回収経路から。従来の同枠は各期のZIP、製品の比較は production-score で確認できる。試作後の通し成績は未測定。
* [Python 3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e271-v1。非公開受入原本は同梱しない。

```sh
python3 -B verify_modeling.py e272
git diff --exit-code 19d1da14 cpe-e272-v1 -- cpe tests study_components224.py study_margin272.py study_workpiece272.py cross_use271.py docs/e272-protocol.md
```
