# E252　既知注文の診断と横断検証

[事前条件](../../docs/e252-protocol.md) ／ [比較結果](../../docs/e252.md) ／ [E225以降の到達範囲](../../docs/e252-review.md)

* 43e8be8で新しい発注を固定。49b3710で運転と観測条件を固定。[会場の4回](shared.json)と[履歴の条件付き再演](retention.json)を4ea1774で固定。いずれも出荷なし。
* [独立照合](shared-score.json)の null は観測不能。非公開検査が必要な再集計は隔離保管側だけで行う。[柱の移動](scope.json)は研究担当による封印後の補助診断。[横断集計](review.json)は既存の公開記録を使用する。
* [Python 3.12](python312.txt) ／ [Python 3.14](python314.txt)。公開記録の照合と切戻しの基準は以下。旧版利用時は別の作業先へ cpe-e251-v1 を展開する。

```sh
python3 -B verify_modeling.py e252
git diff --exit-code 49b3710 cpe-e252-v1 -- cpe tests docs/e252-protocol.md
```
