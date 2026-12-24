# E43　設計・修復・再判定の証跡

* 未使用3件の[入力版](../../examples/e43/manifest.json)、[通常方式](agent.zip)、[手段選択方式](intent.zip)、[独立採点と資源](summary.json)、[手段の寄与](attribution.json)、[事後分析費](cost.json)。[保証対応](products/s1.json)と[図書館連携](products/s3.json)を納品。陶芸は両方式とも未納品。
* 既知4件の[別集団](../../examples/e43-dev/manifest.json)、[探索台帳](exploration/intent.zip)、[資源](exploration/summary.json)、[寄与](exploration/attribution.json)、[事後分析費](exploration/cost.json)。[アーカイブ](products/c1.json)、[鳥類調査](products/c2.json)、[ワークショップ](products/c3.json)を納品。編集は未納品。
* products は出荷許可を受けた policy.json の原本コピー。契約の操作IDと併読する。各ZIPの注文ID/runs/jobにG1、G2、各試行の状態、G3、検査、ゲート、許可と工程別イベントを保存。却下時は許可・製品なし。評価時刻、来歴には信頼されたローカル保管が必要。

```sh
git worktree add --detach ../check43 cpe-e43-v1
cd ../check43
python3 -B bench_playbook.py audit examples/e43-dev records/e43/exploration
python3 -B bench_playbook.py audit examples/e43 records/e43
for folder in records/e43 records/e43/exploration; do
  python3 -B attribute_intent.py "$folder" | diff - "$folder/attribution.json" || exit 1
done
python3 -I -B grade_playbook.py examples/e43/s1.json records/e43/products/s1.json
python3 -B -m unittest discover -s tests -p '*playbook*'
```

実運転には[E41と同じ設備](../e41/pilot/runs/job/objective.json)のファイルパスを環境変数 E9_Q40 と E4_SERVER に指定する。新しい隔離ディレクトリでのみ実施。停止は各注文領域の STOP。停止・資源超過などで再生不能な未確定物は .pending に隔離し、手動で出荷しない。

```sh
room=$(mktemp -d)
python3 -B -m cpe.playbook produce examples/e43/s1.json "$room/job" --mode intent
python3 -B -m cpe.playbook verify examples/e43/s1.json "$room/job" --mode intent
python3 -B bench_playbook.py run examples/e43 "$room/orders" agent intent
python3 -B bench_playbook.py score examples/e43 "$room/orders" "$room/report"
```

同じ計算条件でも生成結果や時間は変動する。採否は受入条件で判断する。実行中に差し替えず、新規注文を agent に限定するか、別作業域の cpe-e42-v1 または増設前の cpe-e40-v1 に戻す。既存サービスへの配備は行っていない。
