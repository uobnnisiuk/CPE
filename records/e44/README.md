# E44　操業記録と再現

[研究判断](../../docs/e44.md) ／ [比較条件](../../docs/e44-protocol.md) ／ [新規注文](../../examples/e44/manifest.json) ／ [既知の再試験](../../examples/e44-dev/manifest.json)

|試験|保存したもの|
|---|---|
|探索|[入力・推論・観測・製品](exploration/conflict.zip)、[集計](exploration/summary.json)、[2案目までの一致と選択肢の再採点](exploration/attribution.json)、[診断費](exploration/cost.json)、[編集の納品物](products/c4.json)|
|未使用|[E43方式](intent.zip)、[E44方式](conflict.zip)、[集計](summary.json)、[事後照合](attribution.json)、[診断費](cost.json)、[両群同じ製品](products/t1.json)|
|横断監査|[全注文・全案](all-orders.json)。初回からの配列で true は独立した形式検査に合格した案。既知探索と動作確認を含む。1注文の複数回の評価を独立した新規成功とは数えない|

各注文の runs/job で objective は設備版と予算、g1 は要求、g2 は制御案の全版、instance は有効な親と状態、g3 は結果。events.jsonl の Inference に指示・応答、Tool に手段選択範囲と消費競合、Progress に再利用・失効を記録。出荷した場合のみ、製品版と検査の結合、gate、permit、policy を追う。全て模擬環境の研究用課題。注文に記載されていない暗黙の要件までは受け入れていない。

## 再検証

```sh
git worktree add --detach ../check44 cpe-e44-v1
cd ../check44
python3 -B audit_playbooks.py | diff - records/e44/all-orders.json
python3 -B bench_playbook.py audit examples/e44-dev records/e44/exploration
python3 -B bench_playbook.py audit examples/e44 records/e44
python3 -B attribute_conflict.py records/e44/exploration records/e43/exploration records/e43 | diff - records/e44/exploration/attribution.json
python3 -B attribute_conflict.py records/e44 | diff - records/e44/attribution.json
python3 -B -m unittest discover -s tests
```

[横断監査](../../audit_playbooks.py)はCoreを読み込まず、保存注文ごとに全ての計画から製品候補を復元して独立採点する。保管・出荷のハッシュ参照、未出荷での製品不在と公開した製品コピーも照合する。E41〜E43の全イベントと制御の再生には各タグを使用する。手順は[E41](../e41/README.md)、[E42](../e42/README.md)、[E43](../e43/README.md)。製品・制御の再生と当時の計測値の追認は異なる。稼働時間、電力、運転環境の真正性は再生だけでは検証できない。

## 運転・切戻し

隔離したLinux環境に限る。実推論時のみ[設備版](../e41/pilot/runs/job/objective.json)と一致するローカルの E9_Q40 と E4_SERVER を設置する。モデルやバイナリ、鍵は配布しない。常設サービスに接続せず、専有する一時作業域とループバックで実行する。推論は各注文で起動・終了する。外部の行動は発火しない。研究用の明示指定のみ。GUI経由の本番受注や実行中の自動切替は未提供。

```sh
room=$(mktemp -d)
python3 -B -m cpe.playbook produce examples/e43/s1.json "$room/order" --mode intent
python3 -B -m cpe.playbook verify examples/e43/s1.json "$room/order" --mode intent
python3 -I -B grade_playbook.py examples/e43/s1.json "$room/order/runs/job/policy.json"
python3 -B bench_playbook.py run examples/e44 "$room/live" intent conflict
python3 -B bench_playbook.py score examples/e44 "$room/live" "$room/report"
```

個別中止は当該作業域の STOP をラッチし、新規受付を停止。未確定の .pending は隔離し、再出荷に転用しない。異なる実装版での再開も行わない。旧方式に戻す場合は新規作業域で intent を指定、または別の作業ツリーに cpe-e43-v1 を展開する。E40の既存運転へは cpe-e40-v1 と当時の検証手順を使用。

## 回帰試験

依存関係照合と全試験は [Python 3.12.3](python312.txt) と [Python 3.14.11](python314.txt) で各424件合格。停止、過予算、権限外提案、工程版の失効、QA拒否、再封印した変更、未完成品の隔離を含む。決定的な応答を与える異常制御試験は軽量モデルの実績から除外した。全件の機械照合では35運転、98案、9件の出荷許可を突合。講演準備1件と同一注文の比較群・開発試験を含む。
