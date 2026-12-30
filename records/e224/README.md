# E224　G1からの部分制作と組立

[運転の固定条件](../../docs/e224-protocol.md) ／ [追加診断の範囲と決定時点](../../docs/e224-follow.md) ／ [結果と採否](../../docs/e224.md)

* [運転順序](campaign.json) と同階層の12本のZIP、[受入・出荷](results.json)、[独立対照の校正](calibration.json)、[記録の変更検出](challenges.json)。運転ごとの納品の有無は results.json の file 欄で確かめる。出荷記録が同じ内容でも、受入対象と来歴の版を取り違えない。
* [工程・予算](capacity.json) には製品への初回検査と最終稿、成立の増減、実際の発注、校正、組立、採否、設備操作を収録。first は初めて全体として試した候補、calls は各推論。部品から開始した場合に両者は一致しない。[独立採点の推移](movement.json) は事後集計のみ。
* [発注した部分と相互利用](parts.json) は、原要求に基づく部品ごとの初回応答を取り出して、受渡し前に単独で原契約の公開検査を適用した結果。trials は外側の空白を除いた定義本文が同一だった稿。文面の一致だけで呼出先を含む計算の一致や因果的な寄与は断定しない。[独立再評価](parts-score.json) とともに閉じた後の診断で、受入判断に使わない。
* [局所制作を予約した再生](slot.json) は同じ初稿からの8組。[公開例を戻した追加診断](examples.json) と [その独立集計](examples-score.json) は出荷確定後の4応答。いずれも運転と納品の集計に加えない。
* [従来方式の納品物の一つ](products/baseunitb/q1/runs/dispatch/library.py.txt) と [対応する判定](products/baseunitb/q1/runs/dispatch/decision.json)。7件の出荷記録はすべて同じ1注文に対するもの。
* [Python 3.12](python312.txt)・[3.14](python314.txt) 各1,122件。生産実装と試験はE223と同じ 53b539d の記録。両版の分析と受入記録はそれぞれのタグから再生する。

タグを保持した Linux x86-64、Python 3.12 と libseccomp のクローンで再生する。公開再生は新たな推論を行わない。保存した成果物や検査案は隔離設備でのみ実行する。

```sh
python3 -B verify_modeling.py e224
git diff --exit-code f785e5e cpe-e224-v1 -- cpe tests examples/e224 bench_studio.py studio_evidence.py exam_studio.py docs/e224-protocol.md
git diff --exit-code cpe-e223-v1 cpe-e224-v1 -- cpe tests
```

全系列は `./verify_e224_series.sh`。独立検査の保有者は `python3 -B verify_modeling.py e224 "$EXAMS"`。新規運転には E4_SERVER と E9_Q40 を用意し、未使用の出力先で `python3 -B bench_studio.py examples/e224 "$NEW"`。切戻しは cpe-e223-v1 と当時の記録を別展開する。
