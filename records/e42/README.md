# E42　探索と追試の保存記録

|集団|試験条件|台帳と観測|
|---|---|---|
|E41既知4件|[固定入力](../../examples/e42-dev/manifest.json)|[合計](exploration/summary.json)・[全記録](exploration/causal.zip)・[介入別診断](exploration/attribution.json)|
|別保管3件|[新規比較](../../examples/e42/manifest.json)|[合計](summary.json)・[通常](agent.zip)・[再設計](causal.zip)・[介入別診断](attribution.json)|

`cpe-e42-v1` の隔離作業域で下記を実行する。各ZIPに納品可否を問わず注文と工程の全版、モデルの実応答、局所検査・資源計量・封印を保存。照合時に新しい推論は行わない。全注文終了後に[外部採点器](../../grade_playbook.py)が納品分を検査し、補足診断では不合格の中間案も評価する。

```sh
python3 -B bench_playbook.py audit examples/e42-dev records/e42/exploration
python3 -B bench_playbook.py audit examples/e42 records/e42
for batch in records/e42/exploration records/e42; do
  python3 -B attribute_playbook.py "$batch" | diff - "$batch/attribution.json" || exit 1
done
python3 -B -m unittest discover -s tests -p '*playbook*'
```

再生産は[E41のローカル設備](../e41/README.md)を参照。新規作業域で `python3 -B bench_playbook.py run examples/e42 "$room/orders" agent causal`、続けて `python3 -B bench_playbook.py score examples/e42 "$room/orders" "$room/report"`。探索分の入力は examples/e42-dev、方式は causal 単独。比較群の削除・順序変更はマニフェスト違反として拒否する。旧版の記録は当時のタグで再生する。
