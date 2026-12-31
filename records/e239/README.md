# E239　依存の存在を出題条件にした限定試験

[実績と採否](../../docs/e239.md) ／ [事前条件](../../docs/e239-protocol.md) ／ [事後支援](../../docs/e239-followup.md)

* [陳列の注文](../../examples/e239/q1.json)、[校正](calibration.json)、[運転順](campaign.json)、[独立受入](results.json)、[正式発行版](products/basealoneb/q1/runs/dispatch/library.py.txt)。ZIP内に生成と判断の来歴。a は71、b は83。[資源・各稿と機会](production.json)、[独立条件の変化](movement.json)、[履歴の成立の和](production-score.json)、[改変検出・復旧](challenges.json)。未測定は null。
* [供給元の比較](source.json)と[独立の照合](source-score.json)、[制作枠の交差](method.json)は運転後の分析。[研究担当の指定した分解](increment.json)は c3dc1ce で公開側を固定。追加範囲を分割して[事後照合](increment-score.json)。extra_failures は空列の後に単独在庫を昇順に並べ、報告ごとに連結した追加試験の1始まりの番号。1003は在庫0の第2報告。独立受入の試験内容は公開しない。
* 4fed69eで実生産し8bb32f0で成績を固定。生産コードと試験はE237の実装と同一。[Python 3.12.3](python312.txt)と[3.14.11](python314.txt)の各1,200件は同じ回帰結果を参照する。

```sh
python3 -B verify_modeling.py e239
git diff --exit-code cpe-e237-v1 cpe-e239-v1 -- cpe tests
git diff --exit-code 4fed69e cpe-e239-v1 -- cpe tests examples/e239 docs/e239-protocol.md bench_studio.py studio_evidence.py exam_studio.py
git diff --exit-code a49e6bd cpe-e239-v1 -- study_source238.py records/e239/source.json
git diff --exit-code c3dc1ce cpe-e239-v1 -- records/e239/increment.json
```

全系列は `./verify_e239_series.sh`。受入資料の権限がある環境で `python3 -B verify_modeling.py e239 "$ROOT"`。実推論には4fed69eを別展開して、既設の E4_SERVER と E9_Q40 を指定し `python3 -B bench_studio.py examples/e239 "$NEW"` を未使用の出力先へ実行する。切戻しは `git worktree add --detach ../cpe-e238 cpe-e238-v1`。研究開始前は同様に cpe-e236-v1 を使う。既存本番への反映なし。
