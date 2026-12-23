# E34　試験設置の成果物と検査記録

[実測と採否](../../docs/e34.md) ／ [設置手順](../../docs/e34-service.md) ／ [検証ログ](verification.txt)

|資料|内容|
|---|---|
|[初版](dossier.zip)・[再編集](remix.zip)|実機が選んだ資料からCoreが作成した本文と出典台帳。合成例のため公開可能。再利用撤回前に実取得したファイルと一致|
|[準備・確定の証跡](evidence.zip)・[決定履歴の投影](decisions.json)|入力・推論・出典・QA・許可の照合用。試験の操作者と対象版、前後の記録のハッシュを保存。設置DBや審査用の許容集合は含めない|
|[初版の審査](dossier-review.png)・[再編集の審査](remix-review.png)|1件目と2件目の審査前。2件目は継承済みの引用を表示。画面は縦スクロール。背景の一部を非表示にした|
|[撤回](withdrawn.png)・[依存した納品](revoked.png)・[実測](summary.json)|元注文と派生注文の状態、個別判定数、Web上の経過、出荷物のハッシュ、再取得拒否|

## 保存記録からの検証

完全なGit履歴で cpe-e34-v1 をチェックアウトして実行する。モデルや設置鍵は不要。過去の推論応答を再生し、実際の検査処理は再実行する。E34はこの設置版で、E32・E33はそれぞれ指定のコミットから制御器を復元する。

```sh
python3 -B audit_folio.py 32
python3 -B audit_folio.py 33
python3 -B e34_evidence.py
```

公開の整合性検査は、保存済みの審査を信頼する。意味の再採点には管理下の対応する審査表を --held で渡す。E34にはE33の表を使う。台帳のハッシュだけで審査者の正しさや本人性を保証するものではない。E31の過去記録は cpe-e31-v1 で [同版の手順](../e31/README.md) を使う。

## 実機でやり直す場合

[操作スクリプト](../../examples/e34_browser.cjs) は新規試験領域専用。Playwright 1.51.1 と Chromium を使用。今回使った既設の @sparticuz/chromium 133.0.0 を使う場合に限り BUNDLED_CHROMIUM=1 を指定する。サーバーをループバックで起動し、ブラウザ操作機側の引数を設定する。認証情報は新規 init の出力を権限を制限した別ファイルから標準入力に渡す。審査表の内容をサーバーに渡す経路は設けていない。

```sh
node examples/e34_browser.cjs "$port" "$new_output" "$review_file" captions-first captions-remix < "$trial_keys"
```

運転終了後、独立した作業コピーで records/e34 の代わりに同じ相対パスの空ディレクトリを用意し、今回生成した summary.json をそこに置く。python3 -B e34_evidence.py --held "$review_file" --capture "$trial" で専用の合成試験のみを書き出す。別の注文が入った設置領域では使わない。公開前に内容を再確認する。ブラウザ試験の操作は人間の判断の代行であり、実ユーザーの主観評価や所要時間ではない。
