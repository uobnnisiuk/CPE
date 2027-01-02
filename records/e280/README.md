# E280　実物から作業の残りを見直す

[実測と判断](../../docs/e280.md) ／ [比較条件](../../docs/e280-protocol.md) ／ [公開記録の39開始](sites.json)

* 基準 cpe-e279-v1。操業 c7b37e44、費用と先行記録の照合 4c3ee09b。分岐前の予約は各開始・方式のJSON、実際に復元した時点は [comparison.json](comparison.json)。旧注文・実物・機種・上限・seed・操作・観測と残枠を照合。予約の時間は元の生産全体の値を控除。各下位ディレクトリのZIPは復元分を含む。
* 既知11継続を 51ee73a3 で封印。[費用・本文一致・発注](cost.json)で prefix は旧先行、tail は分岐後、cold は復元検査、total は単独相当。経過時間は実測分で、after_ns は再演確認を含む。actual は新規実費、including_old は旧対照各1回込み、standalone_sum は全経路を単独で実施した相当費。peer_by_draft と peer_at_end は対象関数の本文一致。null は比較できる実物なし。出所や実際の利用はG3と関数本体で別途確認する。
* [独立再検査](cost-score.json)の final は保持稿。未観測は null。dc64abfb の[差分](delta-score.json)で gained・lost は同じ開始の旧保持稿比、outside は元の回の同じ注文で観測できた全体稿の和集合の外。保管部品や支援は含まない。いずれも元の出荷判断は変えない。
* 61533c5d に[研究担当の限定介入](scope.json)と出力を保存し、[独立条件で照合](scope-score.json)。紙芝居は最後の局所案、他は初回組立が起点。点数の順序はG1の担当順。支援案を操業に戻さない。
* [Python 3.12](python312.txt) ／ [3.14](python314.txt)。初回は各1,307中1件、方式目録の期待値が旧版のまま。cfb96741 で比較名3個の両開始を試験に追記した。判定数を維持し、生産コードは不変。全試験を各版4分割で再実行。初回ログも非公開で保管。切戻しは別作業先で cpe-e279-v1。公開再検証は追加推論不要。

```sh
python3 -B verify_modeling.py e280
git diff --exit-code c7b37e44 cpe-e280-v1 -- cpe examples/e280 study_fork274.py study_start280.py study_sites280.py
git diff --exit-code cfb96741 cpe-e280-v1 -- tests
```
