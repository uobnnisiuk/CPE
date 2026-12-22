# Cognitive Production Engineering | CPE

一つの開発バックログを読み、制御・品質・出荷の担当別に分類した工数付き作業票を作る、ローカルで完結する研究用の初号機。CPU 上で文字 bigram の多項ナイーブベイズを学習し、各票に対する推論結果を工程内で評価する。原文・配属・順序・合計を別プロセスで全件照合してから提供する。

**初号機は `cpe-starter-v1` で固定済み。** 操業後の3ロットで手直しを8回から1回に減らした `coverage` を選択できる。既定は初号機と同じ `title-first`。 [研究報告](docs/research.md) · [再現と引継ぎ](HANDOVER.md) · [比較条件](docs/experiment.md)

## 改善版で1ロット生産する

```sh
python3 -B -m cpe run new-work examples/ops.json examples/ops.gold.json --strategy coverage
python3 -I -B verify.py .cpe/runs/new-work examples/ops.json examples/ops.gold.json
cat .cpe/runs/new-work/delivery.json
```

## 基準動作を再現する

Linux、CPython 3.12.3、標準ライブラリのみ。単独ユーザーの信頼できるローカルディスク上で、リポジトリのルートから実行する。GPU、外部サービス、資格情報、常駐プロセスは使わない。新しいチェックアウト、または未使用の実行名で始める。

```sh
python3 -B -m unittest discover -s tests -v
python3 -B -m cpe run demo examples/pilot.json examples/pilot.gold.json
python3 -B -m cpe audit demo
python3 -I -B verify.py .cpe/runs/demo examples/pilot.json examples/pilot.gold.json
cat .cpe/runs/demo/delivery.json
python3 -B -m cpe trial bounded examples/pilot.json examples/pilot.gold.json --source demo
cat .cpe/runs/bounded/review.json
```

成功時の製品は [保存例](records/starter/runs/pilot/delivery.json) と同じバイト列になる。試行回数を1にする提案は独立した試験区画で棄却される。試験での棄却を正しく記録できれば trial 自体は正常終了する。新規入力は [事前仕様](docs/protocol.md) に従う。検査担当が用意する全件の期待値を gold に分離する。機械学習器に正解表は渡さない。一般の未知課題への分類精度は保証しない。

* 1回ごとにプロセスは終了する。run の終了コード0は提供、2は拒否・停止・予算切れ。結果は `.cpe/runs/<name>/summary.json`。同名は上書きしない。期限は許可判定時、使用量は設備に渡した呼び出し数で測る。
* 入力変更後の差分生産は新しい実行名で run に `--previous demo` を付ける。前回の L4 判断が Continue のときだけ、同一 batch の未変更票を再利用し、統合と独立検査は必ずやり直す。新しい入力と正解を揃える。監査用に元のファイルも残す。
* 別端末の同じディレクトリで `python3 -B -m cpe stop` により権限を遮断する。許可済みの計算または最終コミットは完了し得る。停止コマンドの正常終了をもってワーカー解放を確認する。ラッチ確認は `python3 -B -m cpe status`。原因を解消し、不完全な実行を隔離してから管理者が `python3 -B -m cpe resume` で解除し、新規名で再投入する。既存の成果物を取り消す機能はない。
* 中断・I/O 障害時はファイルが残り得る。manifest が揃い、Delivered と記録され、独立照合も通ったものだけを使う。異常時は保全・照合後に別名で再実行。証跡は秘密の入力も含むため `.cpe` は共有しない。

[設計・図面対応](docs/design.md) · [判定条件](docs/protocol.md) · [初号機の検証](records/starter/README.md)
