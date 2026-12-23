# E22 追加確認と独立評価

[先頭選択](passive/traces.zip) ／ [能動選択](active/traces.zip) ／ [注文別費用と採否](results.json)

| 方式 | 初版・最終独立合格 | 流出 / 提供 | 除外 | 準備を含む秒 | 準備秒 | 入力 / 出力トークン | 良品/時 |
|---|---:|---:|---:|---:|---:|---:|---:|
| passive | 2・2 / 4 | 2/4 | 31/83 | 41.570 | 0.773 | 1976 / 114 | 173.20 |
| active | 2・2 / 4 | 2/4 | 34/83 | 38.973 | 0.814 | 1970 / 114 | 184.75 |

各4推論、8検査、16回の探索。各群で4件の照会、再照合、確定後の方式選択、生成段階での再探索を含む。実際の人間の回答待ち時間は測っていない。プレフィックスは方式名。[出荷物の複製](products/) と台帳内のうち **cycle と triage は両方式とも不適合。再利用禁止**。評価用の出荷記録は削除していない。

## 再現

履歴とタグを含むcloneで `python3 -B audit_e22.py`。発注時の資料から全入力の候補ペアを列挙して質問を独立照合し、G1〜G3、各承認と提供品を固定版で再生する。管理者の隔離環境のみ `--held "$HELD_DIR"` で回答の真正性と非公開採点も照合できる。モデルは[E20と同じ設備](../e20/README.md)。実推論は未使用の出力先を指定する。

```sh
ref=3e2dccf0b55f3d3eef60276ef8bc292811c7041f
for m in passive active
do
  python3 -B bench_e22.py "$m" "$ref" private/new22/$m "$OWNER_DIR"
done
for m in passive active
do
  d=private/new22/$m
  python3 -I -B grade_e22.py "$d/orders" "$d/runs" "$HELD_DIR" "$d/grade.json"
done
python3 -B archive_e20.py 22 private/new22 private/repacked22
```

E22は研究記録の固定。標準業務をこの経路に移さない。復帰は `git worktree add --detach ../cpe21 cpe-e21-v1` とし、実験台帳を新規の発注・出荷根拠にしない。
