# E5 再現・導入・切戻し手順

## 境界

[設備、モデルのハッシュ、信頼境界と発注契約](e4-service.md) を継承する。Linux x86-64、CPython 3.12.3、libseccomp.so.2、POSIXロック、完全履歴付きGitクローンを使用。重みとエンジン、非公開採点例、内部図面と運用設定はGitには含めない。個人用の隔離領域で実施し、既存のサービス、GPUや共有推論ポートは使用しない。研究用コードは任意の利用者を受け入れる公開実行基盤として検証していない。

### モデルを起動しない再検証

```sh
git rev-parse 'cpe-e4-v1^{commit}' 'cpe-e5-v1^{commit}'
python3 -B -m unittest discover -s tests -v
python3 -I -B verify_worker_e5.py
python3 -B replay_e4.py
python3 -B replay_e5.py
```

* E4の記録は当時のコードを一時領域に展開して照合する。E5の再生では元注文・推論・単価・使用量、提出版、公開検査項目の遷移と採否条件を再集計する。比較版を復元し、公開検査による納品物の検証と未出荷品の拒否を確認する。保存表は事後採点結果であり、非公開例を再実行するには次の手順が別に必要。
* 保管者は分離された採点領域で `python3 -I -B rescore_e5.py "$E4_HELD" "$E5_HELD"` を実行する。各変数は各回の非公開テストだけのディレクトリを指し、各親に凍結した grading.json が必要。生成に使う環境に渡さない。検査器はE4タグの凍結版を使用する。期待値・非公開入力をログに記録しない。

### 実機での生産

```sh
export E4_MODEL=/path/to/qwen2.5-3b-instruct-q4_k_m.gguf
export E4_SERVER=/path/to/build/bin/llama-server
src=examples/e4/main/delta.json
python3 -B -m cpe.generative submit demo-e5 --attachment "$src" --policy auto
python3 -B -m cpe.generative verify demo-e5 --attachment "$src"
```

注文IDは毎回新しくする。request は添付から読み取る。UIが `--request` で渡す場合は完全一致が必要。成功時にも両終了コード0、DeliveredとVerified、idとrun、sha256とpackage、実物の版を照合した場合だけ `.cpe/runs/demo-e5/delivery.zip` を提供する。誤答・予算切れ・検査不能・停止・クラッシュ時は提供しない。初回案、実験の versions.zip、.pending、推論履歴は納品対象外。旧業務への振分けは従来どおり。研究用の方式切替は設置側の `runtime.submit(..., loop="e4")` または `loop="e5"` に限定し、発注者が制御方針やテスト設備を変更する引数は設けない。

### 比較試験の新規実施

```sh
work=$(mktemp -d)
python3 -B direct_e5.py "$work/direct"
python3 -B compare_e5.py known "$work/known"
python3 -B compare_e5.py final "$work/final"
```

実装識別は探索 66c35ff、注文比較 b43e0cc。主比較は同一モデルプロセスでE4の固定コミットとE5を同時に読み込み、毎回片方ずつ実行する。E4はgit archiveで展開した独立パッケージで、同一のL0アダプタを使用する。再現用の direct_e5.py には、通信障害時も試験枠を超えて2回目を予約できないよう上限確認を追加した。実測の30件では通信障害はなかった。入力・seed・版を揃えてもCPUや実行時の違いで出力・時間が変動し得る。過去の保存物は上書きしない。

以下は全実行を停止し、採点領域へ移した後に実施する。

```sh
python3 -I -B grade_e5.py direct "$work/direct/runs" "$E4_HELD" "$work/direct/scores.json"
for suite in known final; do
  held="$E4_HELD"
  if test "$suite" = final; then held="$E5_HELD"; fi
  for arm in e4 e5; do
    dest="$work/$suite/$arm"
    python3 -I -B grade_e5.py "$suite" "$dest/runs" "$held" "$dest/scores.json"
  done
done
```

集計用に新しい実験コピーを用意し、既存の `records/e5` を含めない状態で `python3 -B audit_e5.py --retain "$work"` を実行する。監査器は凍結した実験向けで、設備障害・修復試行の未記録や上限違反を検出すると停止する。異常時は生の実績、未確定領域および中断時点を保存し、欠落を除外した成功率を報告しない。

## 運用移行と復帰

1. 本番配備は別決裁とする。承認前の検証ではE4の発注ルーター、環境、停止ラッチ、モデル、ログ領域をそのまま保持し、E5に専用のコード・作業領域・実行アカウントを用意する。外向き通信遮断、ループバック制限、CPU・メモリ・同時実行数制限を設置側で追加する。
2. 上記の検証と空領域での新規発注を確認する。元保全添付を持つ保管者は、未使用の出力先へ `sh e3_reproduce.sh "$work/legacy" /path/to/D01.zip cpe-e5-v1` を実行できる。既存履歴はその時のコードと添付の組で照合する。
3. 承認後の有効化は新規ソフトウェア注文に限定する。過去の履歴や判定を変換しない。異常時は新規振分けを止め、専用領域で `python3 -B -m cpe stop` と `python3 -B -m cpe status` を実行し、進行中の操作の停止確認を待つ。未確定版を隔離する。
4. `git clone -b cpe-e4-v1 --no-local . "$work/e4"` でE4を復元し、元の専用領域へ振分けを戻す。タグの実体は 6955cfe。E4で `python3 -B replay_e4.py` と旧版の回帰検査を実施する。E5の未完了注文、許可、検査履歴は引き継がず、必要な作業は新しい注文として実施する。
