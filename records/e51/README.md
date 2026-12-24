# E51　停滞後の引継ぎと検証

[研究報告](../../docs/e51.md) ／ [事前条件](../../docs/e51-protocol.md) ／ [運転手順](../../docs/workspace.md)

- [監督付き](supervised.zip)と[引継ぎ付き](recast.zip)の全3組。G1・G2・G3、初稿と提出稿、試作・操作・観測、状態の指紋、計画変更、技術判定、時間・資源。
- [審査と提供記録](results.json) ／ [全件集計・共通の推論区間](comparison.json) ／ [メモの受け渡し・元案との一致](transfer.json)。集計値は既知の dev を含む。未使用は fix と reason。
- [集計関数](products/recast/fix/runs/dispatch/module.py.txt) ／ [証拠](products/recast/fix/runs/dispatch/evidence.json) ／ [許可](products/recast/fix/runs/dispatch/permit.json)。生成コードは未信頼資料として扱い、試験は隔離設備を経由する。
- [停止・改変拒否](challenges.json) ／ [Python 3.12](python312.txt) ／ [3.14](python314.txt)。[事後の境界検査](durability.json)は別枠。[追加の対照](../e51x/README.md)も主試験には含めない。

cpe-e51-v1 を展開し、Linux x86-64、libseccomp、Python 3.12 の環境で実行する。

```sh
python3 -B studio_evidence.py check examples/e51 records/e51
python3 -B study_freedom.py records/e51 | diff - records/e51/comparison.json
python3 -B check_handoff.py | diff - records/e51/transfer.json
python3 -B challenge_workspace.py e51 | diff - records/e51/challenges.json
python3 -B verify_minutes_product.py | diff - records/e51/durability.json
python3 -B -m unittest discover -s tests
```

製造側の再生は入力・実装版、操作と応答の結合、道具、技術検査、出荷の照合まで。非公開検査を再実行する管理者は check の最後に保管済みの exam ディレクトリを指定する。匿名の審査票とその確定版を同じ親に置く。新しい比較は[共通の運転手順](../../docs/studio.md)で e48 を e51 に置き換えて実施する。新規の採点を当時の原票に上書きしない。
