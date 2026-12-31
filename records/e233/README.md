# E233　回収した案を保持せずに利用する

[事前条件](../../docs/e233-protocol.md) ／ [追加診断](../../docs/e233-margin.md) ／ [結果・採否](../../docs/e233.md)

* [通常発注の再生と追加の別案](known.json)と[固定後の独立集計](known-score.json)。E231の既知一覧の局所74運転とE232の局所2運転。matched は当時の実推論の照合、omitted は全公開成立後の残り。extras で新旧の稿と操作を追える。product は照合対象の原文にはバイト列のダイジェスト、G3の操作計画には既存の version を使用。独立集計は変更または別案のあった運転のみ。grafts は追加案の順で、移植前の案を含む。null は未測定。
* [全制作後の1案・2案の比較](margin.json)と[別集計](margin-score.json)。独立全体16運転を追加した。inputs は元の稿の後ろに別案を順に追加したときの番号。over_observed はその時点での独立測定が可能だった元稿および先行別案すべての和との差。重複を修正した8909487で固定。初回との違いはE193の局所83で同一本文の再検査が1回減った点。
* [3.12.3](python312.txt)と[3.14.11](python314.txt)の回帰。最初の3.14で関数との対応を妨げた注釈スコープを450d57dで除外。3.12の既知再生は修正前後で同一。標準4B、区分Aの既知分析で、新しい実推論や正式納品を行っていない。

全タグとLinux x86-64の既設隔離実行環境を使用する。

```sh
python3 -B verify_modeling.py e233
git diff --exit-code 6978673 cpe-e233-v1 -- docs/e233-protocol.md
git diff --exit-code 40dcb8d cpe-e233-v1 -- study_reclaim233.py records/e233/known.json
git diff --exit-code 450d57d cpe-e233-v1 -- cpe tests
git diff --exit-code 8909487 cpe-e233-v1 -- study_margin233.py records/e233/margin.json
```

非公開資料の保有環境では `python3 -B verify_modeling.py e233 "$EXAMS"` で公開判断も再生成して固定後の比較を照合。系列検算は `./verify_e233_series.sh`。切戻しは cpe-e232-v1 を当時の記録と別展開する。
