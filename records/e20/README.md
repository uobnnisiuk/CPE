# E20 生産・再検証記録

[標準直接生成](clean/traces.zip) ／ [工程合成](synthesis/traces.zip) ／ [出荷物](products/) ／ [全注文の検証値](results.json)

| 方式 | 初版・最終合格 | 流出 | 生産秒 | 失敗分秒 | 推論回 | 入力 / 出力トークン | 検査回 | 良品/時 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| clean | 3・3 / 4 | 0 | 96.505 | 53.832 | 5 | 2202 / 1009 | 8 | 111.91 |
| synthesis | 1・1 / 4 | 0 | 96.765 | 85.868 | 7 | 4122 / 477 | 2 | 37.20 |

各ZIPは受付時のG1から拒否または出荷までの台帳、計時、隔離採点結果を収録。別掲の製品は同一バイトの複製。初版なしは初版合格に数えない。設備起動は順に6.307秒、4.161秒。外部採点は0.726秒、0.210秒。いずれも生産秒に含めない。各群1巡、固定順の観測であり、速度は長時間稼働の予測値ではない。

## 再現と切戻し

履歴とタグを含む信頼済みcloneのルートでLinux x86-64、libseccomp、Python 3.12を使用。監査は保存時の版をgit archiveで展開して推論の要求・応答を照合し、隔離下で再生する。非公開判定は保存値とハッシュのみ。管理者は採点環境だけで `--held` を付けて再採点できる。

```sh
python3 -B audit_e20.py 20
python3 -B -m unittest discover -s tests -p test_synthesis.py
```

実推論は [設備設定](../../docs/e10-service.md) の E4_SERVER、E9_Q40 を用意し、隔離した作業場所で実行する。既設サービスには接続しない。新規の出力先を使い、独立検査は両群の記録が揃ってから実施。実生成の完全一致は前提にしない。

```sh
python3 -B bench_e20.py 20 clean 0464ffe041587e22ae8f3da3e6823a8f4fe00c7d private/new/clean
python3 -B bench_e20.py 20 synthesis 07d3a0f5ce6347cb26713a7e6ff78b456f117fc8 private/new/synthesis
for a in clean synthesis
do
  python3 -I -B grade_e20.py private/new/$a/runs "$HELD_DIR" private/new/$a/grade.json
done
python3 -B archive_e20.py 20 private/new private/packed
```

新規発注例は `CPE_GENERATIVE_LINE=q40/synthesis python3 -B -m cpe.generative submit trial --attachment examples/e20/parcel.json`。提供品だけを `python3 -B -m cpe.generative verify trial --attachment examples/e20/parcel.json` で検証する。研究用選択を外すには設置設定を元に戻す。旧版全体は `git worktree add --detach ../cpe19 cpe-e19-v1` で別の空の作業領域に復帰する。版ごとの台帳と出荷許可を持ち越さない。

## 確認結果

Python 3.12.3 と 3.14.11 の隔離環境で pip check と全214テスト合格。公開再生は両版、非公開再採点は3.12で実施した。注入試験では不正な式・権限・改変・停止・誤答を遮断し、公開例だけを通る誤った成果物を追加条件付き独立QAで拒否した。これらは実推論の成績に含めない。
