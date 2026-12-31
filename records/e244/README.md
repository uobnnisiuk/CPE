# E244　注文内の実装と適用関係

[結果](../../docs/e244.md) ／ [事前条件と追補](../../docs/e244-protocol.md) ／ [IMP](../../docs/imp-conditions.md)

* 99681b5で試験用の[発注条件](../../cpe/studio/conditions.py)と[試験生産](../../cross_method244.py)を固定。探索で再使用した[実装添付の発注](../e243/supply.json)と同一機会の従来稿を含む。[試験判定と選抜](trials.json)はf2a9206で固定。試験後に見送りの表記と照合を強化。旧記録との差は選抜で適格な枠がなかった開始の明記だけ。
* [利用判断](methods.json)は[既知機会での照合](../../study_methods244.py)。原注文の識別子と開始、部分成果の供給元、発注先、採否の理由、E213の計算結果利用の照合を含む。[独立集計](scores.json)のnewとlostは途中稿比。未測定はnull。
* f2a9206で[交換方法](../../cross_swap244.py)を固定、c461252で[版と公開観測](swap.json)を固定。[独立前後比較](swap-score.json)はその後に集計。追加出荷なし。
* [3.12回帰](python312.txt) ／ [3.14回帰](python314.txt)。再生は追加推論なし。既設設備で異なる試験生産を行う場合は標準のE4_SERVERとE9_Q40で各比較スクリプトにrunと空の隔離出力先を指定。当時の供給源の発注は実績として再使用する。

```sh
python3 -B verify_modeling.py e244
git diff --exit-code 99681b5 cpe-e244-v1 -- cpe/studio/conditions.py
git diff --exit-code f2a9206 cpe-e244-v1 -- cpe tests docs/e244-protocol.md cross_method244.py cross_swap244.py records/e244/trials.json
git diff --exit-code c461252 cpe-e244-v1 -- records/e244/swap.json
```

全履歴は `./verify_e244_series.sh`。正規の独立資料がある場合は `python3 -B verify_modeling.py e244 "$ROOT"` で再検査。切戻しは別作業先で `git worktree add --detach ../cpe-e243 cpe-e243-v1`。本番変更なし。
