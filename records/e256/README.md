# E256　同じ判断をどこで行うか

[探索](../../docs/e256-protocol.md) ／ [選抜条件](../../docs/e256-selection.md) ／ [実測・採否](../../docs/e256.md)

* a4b5ea7で条件、98651c7で[しりとり3発注](commission.json)を固定後に[独立集計](commission-score.json)。899566fで選抜手順、ed57f43で[別注文の3発注と公開判断](selection.json)を固定後に[独立集計](selection-score.json)。
* da3dcd2で既設設備の接続・選択と試験を固定し、8d33429で[旧発注の一致範囲と制作結果](sharing.json)を確定後に[独立集計](sharing-score.json)。null は検査不能。旧記録を使えるのは発注が一致する範囲のみ。納品への算入なし。
* [3.12](python312.txt) ／ [3.14](python314.txt)。公開側は実推論を再実行せずに来歴と公開診断を照合。非公開検査の再集計は隔離保管側。切戻しは別作業先で cpe-e255-v1。

```sh
python3 -B verify_modeling.py e256
git diff --exit-code da3dcd2 cpe-e256-v1 -- cpe tests docs/e256-protocol.md docs/e256-selection.md
```
