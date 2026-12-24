# E41　試験台帳

[4注文](../../examples/e41/manifest.json)と[集計](summary.json)。[通常方式](agent.zip)と[局所修復方式](adaptive.zip)の各ZIPに全注文の入力・計量票と runs/job 配下のG1・全G2・実行状態・G3・イベント・判定・封印を収録。全件 Exhausted。別枠で[講演準備](pilot/input.json)から[実納品](pilot/runs/job/policy.json)まで確認し、別実装でも合格した。初期開発中の操業票はソース版の違いにより再生が拒否されたため、ここには固定版での再運転を収録。比較の差替えなし。

[検査器の照合](challenge.json)は4世界、67,087列挙（合格7件）と20変異。不一致0件。別担当が実装した[採点器](../../grade_playbook.py)はCoreを呼ばずビット表現で判定する。両者とも明示契約を前提とし、契約そのものの誤りは残る。Python 3.12で関連23単体試験と両ZIP再生が通過。故障注入は能力測定から除外。

```sh
git worktree add --detach ../cpe-check41 cpe-e41-v1
cd ../cpe-check41
python3 -B -m unittest discover -s tests -p '*playbook*'
python3 -I -B challenge_playbook.py
python3 -B bench_playbook.py audit examples/e41 records/e41
room=$(mktemp -d)
cp -r records/e41/pilot "$room"/
python3 -B -m cpe.playbook verify "$room/pilot/input.json" "$room/pilot" --mode adaptive
```

実運転は同じローカル設備を E9_Q40 と E4_SERVER に設定し、[設備版](pilot/runs/job/objective.json)を照合する。新規作業域を使用。既存注文や本番の設定を変更しない。

```sh
python3 -B bench_playbook.py run examples/e41 "$room/orders" agent adaptive
python3 -B bench_playbook.py score examples/e41 "$room/orders" "$room/report"
```

停止は各注文作業域のSTOPラッチ。未確定物を出荷しない。切戻しは新規受付を止め、研究用作業域を保持し、別の作業域で cpe-e40-v1 の既存経路を起動する。後続版で過去記録を読み替えない。
