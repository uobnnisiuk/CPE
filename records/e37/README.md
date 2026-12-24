# E37　比較用の合成注文と出荷証跡

[研究報告](../../docs/e37.md) ／ [事前条件](../../docs/e37-protocol.md) ／ [設置・操作](../../docs/e37-service.md) ／ [検証ログ](verification.txt)

|内容|個別|一括|
|---|---|---|
|納品した引用資料|[初版](solo/dossier.zip)・[再編集](solo/remix.zip)|[初版](joint/dossier.zip)・[再編集](joint/remix.zip)|
|準備・確定台帳|[記録](solo/evidence.zip)|[記録](joint/evidence.zip)|
|操作と承認の対象版|[履歴の投影](solo/decisions.json)|[履歴の投影](joint/decisions.json)|
|実測|[ブラウザ](solo/summary.json)|[ブラウザ](joint/summary.json)|
|未回答の画面と実績|[個別](solo/owner-review.png)・[実績](solo/owner-effort.png)|[一括](joint/owner-review.png)・[実績](joint/owner-effort.png)・[検収後](joint/client-accepted.png)|

画面は記録用に一部マスクした。合成注文の実際の審査決定と、審査に使った非公開の許容集合は別に保管する。公開するのは前者。認証情報、私用資料、設置DBは同梱しない。

[採否指標](metrics.json)はE35〜37の実測と事前条件の充足状況。[費用](resources.json)は開発・中断を含む各生産台帳の job/summary.json の和。elapsed_ns はCore工程の累計。assessments は各注文に必要な判断で、グループでの実入力数はブラウザ記録にある。[適用範囲](scope.json)はE33の記録に対する別枠の試験。実操業頻度の推定には使わない。

## 検証

Git履歴を含む正本で cpe-e37-v1 をチェックアウトする。モデルなしでも実行できる。

```sh
python3 -B -m unittest discover -s tests
python3 -B audit_preview.py
python3 -B audit_interruption.py
python3 -B learn_reconsider.py records/e36 --verify
python3 -B e37_evidence.py
python3 -B review_scope.py
python3 -B folio_decisions.py
```

[e37_evidence.py](../../e37_evidence.py) は操作順、版、権限、照合対象、確定済みの審査票、QAと実取得した納品物、入力数を再照合する。[review_scope.py](../../review_scope.py) は全判定パターンの割当試験。[folio_decisions.py](../../folio_decisions.py) は旧実装での再演、再計測との候補・納品物の一致、事前の採否指標を検証する。公開再演は審査の意味的正しさを改めて採点するものではない。前二者は --held に E33の非公開審査表を指定して再採点可能。

## 実機での比較

[ブラウザ試験](../../examples/e37_browser.cjs)には Playwright 1.51.1、Chromium、上記審査表が必要。今回は既設の @sparticuz/chromium 133.0.0 で BUNDLED_CHROMIUM=1 を指定した。各方式で異なる空の試験区画を初期化して順に起動し、試験者側で次のコマンドを実行する。モデルと製造側に審査表を渡さない。第4引数は個別が solo、一括が joint。画面保存先は毎回新規にする。

```sh
node examples/e37_browser.cjs "$port" "$screens" "$rubric" "$mode" < "$trial/access.json"
```

同じ合成例でも設備や動作条件により出力が変わり得る。この試験は保存した2件の候補と受入が再現できなければ停止する。旧タグの再演は [E34の指定版](../e34/README.md) で行う。
