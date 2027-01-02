# E278　返値の衝突があった2開始の照合

[実測と判断](../../docs/e278.md) ／ [固定した比較](../../docs/e278-protocol.md) ／ [既存研究とG1](../../docs/e278-contract.md)

* 基準 cpe-e277-v1、操業版 540f9347。[要求間の反証](contract.json)と[37開始の適用範囲](guard.json)。発注・分岐・費用の再構成 ff752cc5。[旧記録](../e267/baseretunea.zip)と[照明](../e277/baseretunea.zip)の各開始71の先頭3枠だけを復元。[手札の予約](e267.json)・[照明の予約](e277.json)と[後続の開始状態](comparison.json)を照合した。
* 公開検査と比較費用を 2afd959b で封印。[手札](e267)・[照明](e277)の baseviewdutya が入力準備、basereaddutya が同じ根拠による本体再制作。各ZIPの発注は復元分を含む。[費用](cost.json)で prefix は先行、tail は後続、cold は復元時の検査、total は経路別の単独相当。actual は今回の追加実費、including_old は旧運転各1回込み、standalone_sum はすべて別々に実行した相当費。予約 wall_ns は予算から控除する旧経路の生産時間。単独の経過時間は推定しない。
* [元の独立条件での比較](cost-score.json) ／ [各版で増減した成立数](delta-score.json)。差分は 2bbfba9d の事後集計。比較対象は該当注文の当時の運転に限る。outside は当時測定できた全案でも得られなかった成立。複数の成立を合わせて出荷判定しない。
* [既知の適用範囲](scope.json)を b705a435 で固定後、[介入版の再検査](scope-score.json)。手札は合計・対象番号、照明は区間長・灯具番号の順。original は初回組立。方式名は第4枠の実物で、最終保持を意味しない。具体的な変更と補助検査は封印後の支援診断だけに使った。
* [3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e277-v1。以下の公開照合は推論を追加せず隔離検査を行う。

```sh
python3 -B verify_modeling.py e278
git diff --exit-code 540f9347 cpe-e278-v1 -- cpe tests study_fork274.py study_start276.py examples/e278
```
