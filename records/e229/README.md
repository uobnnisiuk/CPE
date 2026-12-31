# E229　既知の操業を再生し、取得済みの応答と追加推論を照合する

[診断条件](../../docs/e229-protocol.md) ／ [実装と観測の分離](../../docs/e229-context.md) ／ [分析と採否](../../docs/e229.md)

* [既存納品と独立制作機会](preservation.json)・[独立再採点](preservation-score.json)。E190〜228の該当運転が分母。実行契約、上限、メッセージ、設備、応答、制作物、既存納品の内容を照合する。新たな納品は行わない。
* [移植が起きた全運転の両経路](branches.json)・[独立集計](branches-score.json)。[追加した二条件](context.json)・[独立集計](context-score.json)。from_receipt が null の推論だけを新規に実施する。ほかは当時の発注と応答を同じ設備の記録に結び付け、予算には全件算入する。
* 各集計の proposal は原契約を再適用した案、retained はその時点の保持。confirmed_new は未観測がなく、過去全稿で成立しなかった条件をその案が得た数。retained_new と retained_missed はそれぞれ保持が全先行稿から新規に得た条件、全先行稿で一度でも成立し保持では得られない条件。初回は先行稿が空。previous_best はその直前までに測定できた最高件数。
* 生産・回帰試験の固定は8e630f6。追加比較の発注は42a6b11。各1,150件の[Python 3.12](python312.txt)と[3.14](python314.txt)の結果を収録。生産側は変更せず、追加した診断と集計をタグの内容で再実行する。

全タグのある Linux x86-64、Python 3.12、libseccomp で公開解析を再生できる。

```sh
python3 -B verify_modeling.py e229
git diff --exit-code b13077a cpe-e229-v1 -- cpe cross_accumulate229.py study_preservation229.py docs/e229-protocol.md
git diff --exit-code 8e630f6 cpe-e229-v1 -- cpe tests
```

独立検査を保有する場合は `python3 -B verify_modeling.py e229 "$EXAMS"` で照合し直す。全系列の入口は `./verify_e229_series.sh`。新規取得は既設の E4_SERVER、E9_Q40 を指定し `python3 -B cross_accumulate229.py run "$NEW"`、`python3 -B cross_context229.py run "$OTHER"` をそれぞれ別の新しい出力先へ実行。後者の分岐対象は公開した継続記録で固定。切戻しは cpe-e228-v1 と当時の資料を別展開する。
