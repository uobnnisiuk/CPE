# E281　博物館ラベルの生産記録と支援診断

[実測と判断](../../docs/e281.md) ／ [事前条件](../../docs/e281-protocol.md) ／ [受注目録](../../examples/e281/manifest.json)

* 基準 cpe-e279-v1。操業実装 c7b37e44、未使用注文と比較条件 5388eb8a。E280の独立結果を開く前に受入識別子を固定した。別担当が検査と公開条件を点検。実施しなかった分岐の発注目録、非公開検査、追加監査は公開しない。
* [担当先行](baseretunea.zip)、[分岐の記録](comparison.json)、[費用](cost.json)、[出荷判定](results.json)、[受入校正](calibration.json)を 63f38a10 で保存。初回組立で両方に不適合があり分岐なし。[各稿の独立成立数](cost-score.json)。公開1/8、独立8/48。正式納品なし。
* 9a57fb6c の[診断用の入力、実測、変更版の識別子](scope.json)と[元の独立検査での照合](scope-score.json)。行末、空白の順。元の初回組立からの増減。変更内容は[研究用の再現手順](../../study_scope281.py)に限定。新しい製品として出荷していない。
* [Python 3.12](python312.txt) ／ [3.14](python314.txt) はE280と同じ生産コード・試験の共通結果。試験目録の修正のみ cfb96741。切戻しは別作業先で cpe-e280-v1。公開再検証では推論を繰り返さない。

```sh
python3 -B verify_modeling.py e281
git diff --exit-code 5388eb8a cpe-e281-v1 -- cpe study_unseen281.py study_fork274.py study_start280.py examples/e281
git diff --exit-code cfb96741 cpe-e281-v1 -- tests
```
