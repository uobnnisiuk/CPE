# E282　実績調査の検証

[実測](../../docs/e282.md) ／ [固定条件](../../docs/e282-protocol.md) ／ [初回](results.json) ／ [配分後](allocated/results.json) ／ [測定と費用](comparison.json)

基準 cpe-e281-v1。01512398 で初回、36608b63 で初回受入を閉鎖。e0c0b66d で再設計を固定し、39eea12d で再試験の受入を閉鎖。各資料について既設 prior と split はG1・受入基準の識別子まで同一。提出対象があれば各回別の2者に匿名審査を依頼。G3に不合格稿が残る。公開物で独立票の整合、別保管物で内容と封印も確認。工程担当・停止・受入は [prior](prior.zip) と [split](allocated/split.zip) を参照。初回には配分工程なし。後続のseed差を含む。出荷0。

公開検証はタグを含むリポジトリで次を実行。登録済みの過去資料を利用し再推論しない。単独方式の記録に対応しない旧集計器に代えて実物の測定参照と最終表を照合。複製上で停止、誤注文、再封印したグラフ・作業物・資源・操作、基準欠落、出荷偽装、無許可ファイルの拒否を確認。Python [3.12](python312.txt)・[3.14](python314.txt)の各1,307件を4分割で実施。切戻しは別の作業先で cpe-e281-v1 を展開する。

```sh
python3 -B verify_modeling.py e282
git diff --exit-code 01512398 cpe-e282-v1 -- cpe tests study_feedback282.py bench_studio.py studio_evidence.py exam_studio.py
git diff --exit-code e0c0b66d cpe-e282-v1 -- examples/e282 docs/e282-protocol.md
```
