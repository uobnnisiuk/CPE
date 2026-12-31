# E242　局所制作の加工条件と活動選択

[結果](../../docs/e242.md) ／ [事前条件](../../docs/e242-protocol.md) ／ [既存IMPとの対応](../../docs/imp-conditions.md)

* 85d8225 で探索・選抜の比較を固定。標準4Bの20発注を[実物と公開判定](trials.json)に記録。7e28867で選抜結果、次の制御、[追加比較の手順](../../cross_ready242.py)を固定。録音再生の欠落検出を追加した。入力と条件選抜は同じ。
* 7551f02 で[残る2発注](ready.json)を固定後に[独立成立と得失](scores.json)を集計。独立の入力と期待は別保管。[制御の再生](routes.json)は旧3方式の同一発注だけを使用。missing は照合できなかった発注の識別子。記録がない枠より後の成否は未測定。既知の診断で正式な再納品なし。
* 標準設備は据置。実験環境はLinux x86-64。回帰は[Python 3.12](python312.txt)・[3.14](python314.txt)。以下は既存の記録で照合する。

```sh
python3 -B verify_modeling.py e242
git diff --exit-code 85d8225 cpe-e242-v1 -- cpe/studio/conditions.py
git diff --exit-code 7e28867 cpe-e242-v1 -- cpe tests cross_conditions242.py cross_ready242.py records/e242/trials.json docs/e242-protocol.md
git diff --exit-code 7551f02 cpe-e242-v1 -- records/e242/ready.json
```

履歴込みは `./verify_e242_series.sh`。正規の非公開資料がある場合のみ `python3 -B verify_modeling.py e242 "$ROOT"` で独立検査を再実行する。切戻しは別作業先で `git worktree add --detach ../cpe-e241 cpe-e241-v1`。
