# E234　未使用2注文の回収・再制作と独立受入

[事前条件](../../docs/e234-protocol.md) ／ [結果と採否](../../docs/e234.md) ／ [封印後の条件](../../docs/e234-parts.md)

* [販売集計](../../examples/e234/q1.json)、[駐車料金](../../examples/e234/q2.json)、[校正](calibration.json)、[運転順](campaign.json)、[封印後の成績](results.json)、[出荷物](products)。開始 a は71、b は83。各ZIPに当時の発注、応答、通常稿、棄却稿、保持、追加案の操作と依存関係がある。
* [実生産の集計](production.json)の orders には各方式の slots、trials、extra、保持、資源、対照と照合した pairs がある。未使用の枠を実測差と区別する。resources.recoveries は元の設備統計、別案の追加は extra と route で照合。[独立での得失](movement.json)、[全先行稿からの変化](production-score.json)、[改変検出と復旧](challenges.json)。未観測は null。独立成績を操業へ渡さない。
* [事後の候補探索](parts.json)は通常の対照8運転とE233の既知92運転。[別採点](parts-score.json)はd958432で提案を固定後に実施。[再構成した駐車料金の別案](diagnostic-only/q2.py.txt)は元の出荷品に加えない。
* [Python 3.12.3](python312.txt)と[3.14.11](python314.txt)は同じ生産ソース・テストのE233と共用し各1,176件。実生産は3.12.3で ff96bd1 を凍結して行った。3.14向け互換修正を含む作業版は最初の採点前照合でG1の入力ハッシュが異なり停止。実生産版で全16運転を再検算し、その版で採点した。成績は079b70aで固定した。非公開の受入と追加監査には公開用データとは別の復元資料を使う。

全タグ、実生産コミットを含むGit履歴、Linux x86-64とPython 3.12の既設隔離実行環境を使う。検算では一時展開した検証用複製の binding.py だけを当時の版に戻す。修正前後の両方のハッシュを要求し、保存記録を変えない。

```sh
python3 -B verify_modeling.py e234
git diff --exit-code cpe-e233-v1 cpe-e234-v1 -- cpe tests
git diff --exit-code ff96bd1 cpe-e234-v1 -- cpe tests examples/e234 bench_studio.py studio_evidence.py exam_studio.py docs/e234-protocol.md ':(exclude)cpe/studio/binding.py'
git diff ff96bd1 cpe-e234-v1 -- cpe/studio/binding.py
git diff --exit-code d958432 cpe-e234-v1 -- study_parts234.py records/e234/parts.json
```

独立資料の保有環境では `python3 -B verify_modeling.py e234 "$EXAMS"`。全系列は `./verify_e234_series.sh`。再び実推論するときは ff96bd1 を別展開し、既設の E4_SERVER と E9_Q40 を指定して `python3 -B bench_studio.py examples/e234 "$NEW"` を別の未使用の出力先で実行する。切戻しは cpe-e233-v1、研究開始時点は cpe-e232-v1 を別展開する。
