# E264　観測の回復と相互依存の診断

[手順](../../docs/e264-protocol.md) ／ [結果と採否](../../docs/e264.md)

* 79c940c [検査前の拒否と後続枠](access.json)。同版で編集提案を発注し a7a1491 で[公開比較](pair.json)を固定、[独立集計](pair-score.json)。駐車料金はE234で受けた注文をE235で診断したため識別子は234。
* c193f6c [別版と成立前提](expose.json)、[担当別の独立集計](expose-score.json)。72d1d17 → 37e26ca [次枠での実推論と既設移植](known.json)、[独立集計](known-score.json)。修理の配列は時間・引継ぎの順。
* 0ee0f50 [既存稿の呼出関係による比較](coupled.json)、[独立集計](coupled-score.json)。04f0460 で研究制御と試験を固定し、30672b9 [既知経路での発注照合](branch.json)と[独立集計](branch-score.json)。aは71、bは83。nullや検査できなかった版は未測定。正式出荷はない。
* [予備集計の再構成](span.json)では各行の末尾が関係の成立を表す。[支援比較の担当別独立集計](span-score.json)は測定後の内訳。条件の選定に使わない。
* [Python 3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e263-v1。非公開入力と受入実装は別管理。

```sh
python3 -B verify_modeling.py e264
git diff --exit-code 04f0460 cpe-e264-v1 -- cpe tests
```
