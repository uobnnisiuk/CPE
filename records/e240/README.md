# E240　問題を捉え直す費用と、既知の発注の照合

[研究記録](../../docs/e240.md) ／ [事前条件](../../docs/e240-protocol.md) ／ [先行技術](../../docs/e240-research.md)

* a8a13b7 で固定した発注から得た[12件の応答と公開判定](questions.json)を47b5c2dで固定。その後の[独立成立と得失](questions-score.json)には試験内容を含めない。[十進数による追加照合](distinction.json)は終了後の研究。発注や出荷に利用しない。
* 8717e4c で選択方法と[過去の同一発注による再生](routes.json)を固定。missing は一致する発注が無かった時点の入力識別子。sources は一致する応答の読み出し先で、実際の選択は views を見る。正式納品の追加なし。
* [Python 3.12.3](python312.txt)・[3.14.11](python314.txt)で隔離回帰。Linux x86-64。タグから公開範囲を再生するには次を実行する。

```sh
python3 -B verify_modeling.py e240
git diff --exit-code a8a13b7 cpe-e240-v1 -- docs/e240-protocol.md cross_question240.py
git diff --exit-code 47b5c2d cpe-e240-v1 -- records/e240/questions.json
git diff --exit-code 8717e4c cpe-e240-v1 -- cpe tests study_routes240.py
```

履歴込みは `./verify_e240_series.sh`。受入資料の復元権限があれば `python3 -B verify_modeling.py e240 "$ROOT"` で独立集計も照合する。切戻しは別作業先で `git worktree add --detach ../cpe-e239 cpe-e239-v1`。既存環境への反映なし。
