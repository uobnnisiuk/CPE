# E250　既知注文での発注と保持

[実測](../../docs/e250.md) ／ [工程条件](../../docs/e250-protocol.md)

* 7f4cc78で共通指示の比較を固定。[新旧の初稿](notice.json)と[64回の検査](observe.json)をd95fe76で固定。判定が揺れ得るため記録と再実行は区別する。
* 2a2dfccで部品の保持と運転条件を固定。[既知の発注の一致と分岐](cycles.json)もd95fe76。既知の試験は出荷なし。全体の独立評価は既存E249と次工程に分離。
* [3.12](python312.txt) ／ [3.14](python314.txt)。公開検証は下記。初稿の再観測は固定した入力と既存の隔離設備でのみ実施する。

```sh
python3 -B verify_modeling.py e250
python3 -B cross_notice250.py observe records/e250/notice.json
git diff --exit-code 2a2dfcc cpe-e250-v1 -- cpe docs/e250-protocol.md
```

切戻しは別の作業場所で cpe-e249-v1 を展開する。新しい比較方式の有効化は不要。

最初の全試験で研究方式の登録検査が両Pythonで各1件失敗。2793760で新しい3方式・2開始を検査の既知リストに追加し、従来の未変更分56条件、seed、同一資源の検査を維持した。再実行は各1,237件合格。生産コードは変更していない。
