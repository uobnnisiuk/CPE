# E23 製品と検証記録

[研究報告](../../docs/e23.md) ／ [設置方法](../../docs/e23-service.md) ／ [40注文の合否と製品リンク](orders.md) ／ [全計測値](results.json) ／ [回帰検証](regression.md)

| 記録 | 合格 / 全件 | 不適合品 | 生産秒 | 推論トークン | 良品/時 |
|---|---:|---|---:|---:|---:|
| [新規・対照](active/traces.zip) | 3/4 | route | 37.999 | 2,041 | 284.22 |
| [新規・実験](diverse/traces.zip) | 4/4 | なし | 40.306 | 2,112 | 357.26 |
| [既知・探索のみ](exploration/diverse/traces.zip) | 3/4 | cycle | 41.575 | 2,100 | 259.77 |

**不適合品は検証用の記録であり、使用禁止。** 新規の実験群が生産した [無線](products/diverse-radio.zip)、[現金収支](products/diverse-invoice.zip)、[配送間隔](products/diverse-route.zip)、[用紙消費](products/diverse-printshop.zip) は各5公開例と24独立例に合格。初回と最終が同一。質問が変わったのは無線・配送間隔・用紙消費、出荷物のバイトが変わったのは配送間隔だけ。

台帳内の queries と orders は照会と回答確定後の注文、.intake-ask と .intake-bind は各処理の監査記録、runs はG1〜G3、推論、設備利用、検査、判定、出荷。times.json は注文別の準備・実行と設備起動、grade.json は独立検査の件数、判定と指紋。発注者の全回答表、独立採点入力は非公開。全入力の期待値を生産側に渡さない。

新規対照と実験の探索回数は各16回。仮説を識別するために観測する入力数は4から36へ増加し、追加回答後は両方5件。列の変換86,484→110,508回、縮約52,824→65,640回、スカラー結合26,168→28,408回。探索内部の回数は一度に扱う列数が異なる。時間と併記し、演算回数だけではコストを比較しない。

## 再検証

履歴とタグを含む信頼済みcloneで実行する。保存された推論応答を元の要求・予算にだけ適用し、隔離下で再生する。外部採点の非公開部分は判定と指紋の照合に限定する。非公開資料保管者は [採点手順](../../docs/e23-grading.md) のほか、最後の監査に `--held "$HELD23" --prior-held "$HELD22"` を追加して独立再採点できる。

```sh
python3 -B audit_e20.py 20
python3 -B audit_e20.py 21
python3 -B audit_e22.py
python3 -B audit_e23.py
python3 -B report_e23.py
```

別の実推論を比較する場合は [設備条件](../../docs/e23-service.md) を用意し、空の出力領域で以下を実行する。模擬発注者役のファイルは研究用に隔離する。新規の回答を受ける場合には前記設置方法の確認ワーカーを使う。

```sh
base=3e2dccf0b55f3d3eef60276ef8bc292811c7041f
trial=ef5ee7323bcd2d89939a037a87b64e9e90763065
mkdir -p private/new23/exploration
python3 -B bench_e22.py diverse "$trial" private/new23/exploration/diverse "$OWNER22"
python3 -B bench_e22.py --era 23 active "$base" private/new23/active "$OWNER23"
python3 -B bench_e22.py --era 23 diverse "$trial" private/new23/diverse "$OWNER23"
for m in active diverse
do
  d=private/new23/$m
  python3 -I -B grade_e23.py "$d/orders" "$d/runs" "$HELD23" "$d/grade.json"
done
d=private/new23/exploration/diverse
python3 -I -B grade_e22.py "$d/orders" "$d/runs" "$HELD22" "$d/grade.json"
python3 -B archive_e20.py 23 private/new23 private/packed23
python3 -B archive_e20.py 23 private/new23/exploration private/packed23/exploration --exploration
```
