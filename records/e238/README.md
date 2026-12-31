# E238　未使用2注文と、封印後の寄与の識別

[実測と判定](../../docs/e238.md) ／ [事前条件](../../docs/e238-protocol.md) ／ [供給元の比較](../../docs/e238-source.md) ／ [支援範囲](../../docs/e238-followup.md)

* [調合](../../examples/e238/q1.json)と[年鑑](../../examples/e238/q2.json)。[校正](calibration.json)、[運転順](campaign.json)、[最終受入](results.json)、[正式発行1件](products/basealoneb/q1/runs/dispatch/library.py.txt)。a は71、b は83。ZIPに発注・応答、G3の各稿と判断。[運転の照合](production.json)は候補の検討と実際の介入を分ける。[独立条件の変化](movement.json)、[先行稿の和と比較](production-score.json)、[改変検出・復旧](challenges.json)。未測定は null。
* [材料の入替](source.json)と[別採点](source-score.json)。追加案0。[上流変更](offset.json)と[共通手続きの抽出](shared.json)の[事後照合](later-score.json)。[発注の事後照合](method.json)では同じ運転の第2枠までと独立全体制作の第3枠以降を使い、発注と応答の一致を要求した。受入資料の操業利用、支援による正式発行はない。
* f175d6d で実生産。追加診断は4ad5dafで結果を開く前に条件を固定し、運転の成績はcb4d919で固定した。回帰は同じ実装・試験のE237と共通。[3.12.3](python312.txt)、[3.14.11](python314.txt)各1,200件。

```sh
python3 -B verify_modeling.py e238
git diff --exit-code cpe-e237-v1 cpe-e238-v1 -- cpe tests
git diff --exit-code f175d6d cpe-e238-v1 -- cpe tests examples/e238 docs/e238-protocol.md bench_studio.py studio_evidence.py exam_studio.py
git diff --exit-code 4ad5daf cpe-e238-v1 -- docs/e238-source.md study_source238.py
git diff --exit-code 2186883 cpe-e238-v1 -- records/e238/source.json
git diff --exit-code 20967cb cpe-e238-v1 -- records/e238/offset.json study_offset238.py
git diff --exit-code d4c084e cpe-e238-v1 -- records/e238/shared.json study_shared238.py study_later238.py
```

履歴を含む確認は `./verify_e238_series.sh`。受入資料の保有環境では `python3 -B verify_modeling.py e238 "$ROOT"`。実推論はf175d6dを別展開して既設の E4_SERVER と E9_Q40 で `python3 -B bench_studio.py examples/e238 "$NEW"` を未使用の出力先に実行する。切戻しはE237、研究開始時点はE236を別展開する。非公開検査と追加監査は別保管。
