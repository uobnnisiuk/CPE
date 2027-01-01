# E258　いつ担当の単独制作を見直せるか

[事前条件と追試の固定](../../docs/e258-protocol.md) ／ [実測と採否](../../docs/e258.md)

* 7bf5193 で[既知機会](slots.json)と仮説生成条件、2e54d0b で[公開例ありの応答](scope.json)を固定。831824e で公開例を省く比較を追加し、c659275 で[追加4件](omit.json)を固定。[入力と期待の確認](screen.json)は別途実施。試験の trial.product は比較先の既存製品。新しく制作されたのは proposal であり、製品の生成としては数えない。
* c4b799c で生産実装・試験、50d2ce3 で[発注の再演](revisit.json)を固定。その後に[独立照合](revisit-score.json)と[同じ入力での誤りの重なり](propagation.json)。非公開入力と別解の実装は隔離保管。元の発注が異なる場合はその応答を使わず、E257の第5枠の比較は元の事後診断の記録を明示した。独立 null は検査不能。
* [3.12](python312.txt) ／ [3.14](python314.txt)。公開確認は以下。切戻しは別作業先で cpe-e257-v1。

```sh
python3 -B verify_modeling.py e258
git diff --exit-code c4b799c cpe-e258-v1 -- cpe tests docs/e258-protocol.md
```
