# E4 連携、再現、配備と切戻し

この手順の範囲は隔離したローカルワーカー。常駐サービス、外部API、UIへの適用操作は含めない。

## 動作環境

Linux x86-64 の信頼できる個人用区画で CPython 3.12.3、libseccomp.so.2、POSIXロックと同一ファイルシステム内のハードリンク・renameを使う。CPU推論は4スレッド、単一スロット。モデルは [Qwen2.5-3B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF) の `qwen2.5-3b-instruct-q4_k_m.gguf`。既存のローカル資産を再利用した。ライセンスと配布条件は取得先で確認する。重みは正本に含めない。

[llama.cpp b7100 Linux x64 配布物](https://github.com/ggml-org/llama.cpp/releases/download/b7100/llama-b7100-bin-ubuntu-x64.zip) を展開し、同梱の共有ライブラリを同じディレクトリに置く。配布ZIPの SHA-256 は `a34d005333ede5f4f1c327667cce2546ef77ced1263b666199d97896b8e1e09e`。承認されたオフライン資産を指定する例を示す。

```sh
export E4_SERVER=/path/to/build/bin/llama-server
export E4_MODEL=/path/to/qwen2.5-3b-instruct-q4_k_m.gguf
sha256sum "$E4_SERVER" "$E4_MODEL"
```

| ファイル | SHA-256 |
|---|---|
| llama-server | `33e6c0c82fb801841565481acd9d5e6ff03bcd84671553696ba2ed5006a48c49` |
| GGUF | `626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d` |

アダプタが両ファイルを起動時に検査する。配布物全体も事前に照合して読取専用で配置する。モデルを開くたびにローカル専用プロセスを起動し、終了時に自分の子だけを停止する。他サービスのポートやモデルを指定する設定はない。発注本文や添付を外部に送信しない。

## 発注

完全なチェックアウトのルートで実行する。発注IDは未使用の英小文字始まり、英小文字・数字・ハイフン計64文字以内。`--request` は添付の request と完全一致。省略時は添付から取得。複数言語に対する精度は保証しておらず、今回は英語の自然言語仕様で実証した。

```sh
q='List unique sensor IDs with readings outside an inclusive operating band.'
src=examples/e4/main/delta.json
python3 -B -m cpe.generative submit job-e4 --request "$q" --attachment "$src" --policy auto
python3 -B -m cpe.generative verify job-e4 --request "$q" --attachment "$src"
unzip -p .cpe/runs/job-e4/delivery.zip solution.py
```

* 入力はUTF-8のJSONオブジェクト1個。`request` に目的、`functions` に1〜3件のIFを記載。各IFは `name`、位置引数名 `args`、必須直接呼出先名 `uses`、自然言語仕様 `spec`、公開例 `tests` からなる。各例は `args` に入力値の配列、`expected` に返却値。JSONの入出力、厳密な型、破壊的変更なしを前提とする。定義は [入力検証](../cpe/generative/planning.py) と [作例](../examples/e4/pilot.json) を参照する。
* CLIの方針は auto、自動、自動（CPEに一任）。注文から比較群・設備・コスト枠・実行ファイルを指定させない。E1は既存の開発票、E2/E3は `cpe.orders`。新しいソフトウェアIF契約が明示された場合だけ `cpe.generative` に振り分ける。任意ファイルと破損した旧形式を自動で読み替えない。
* [既存UI契約](e2-service.md) に合わせ、両方終了0、Delivered と Verified、run と id、package と sha256 と実物が一致した場合だけZIPを配信する。verify はモデル不要。検査済み生成コードをサービス自身へインストールしない。失敗・判定不能・終了2・異常終了・確認不能の提供は禁止。Blocked と Exhausted は履歴で区別する。
* 実行履歴に版、添付、元要求、結果、実績を対応付ける。推論記録には仕様・中間コード・公開例・欠陥内容が入るので閲覧制限を適用する。`.cpe/.pending` は非公開。クラッシュ時に残ったIDは隔離し、手動公開や再使用をしない。新しいIDで再発注する。

## 実験の再現

```sh
python3 -B -m unittest discover -s tests -v
python3 -B replay_e4.py
python3 -I -B audit_e4.py records/e4/main
python3 -I -B audit_e4.py records/e4/holdout/prefix-v1
python3 -I -B audit_e4.py records/e4/holdout/bound-v2
```

監査は保存された台帳・実物・実績・外部判定の整合を再集計する。非公開テストを再実行した証明とは区別する。新規の本比較には凍結時のコミットを展開する。実行済みディレクトリを流用しない。

```sh
work=$(mktemp -d)
mkdir "$work/frozen"
git archive 6188402 | tar xf - -C "$work/frozen"
(cd "$work/frozen" && python3 -B compare_e4.py "$work/main" main)
python3 -B study_e4.py "$work/discovery" discovery
python3 -B study_e4.py "$work/holdout" holdout
python3 -B compare_e4.py "$work/post" post
python3 -B fault_e4.py "$work/probe"
```

以下は保管者が別の採点区画で行う。保存済みの全53件に同じ採点を再実行するには `python3 -I -B rescore_e4.py "$HELD"` を使う。`HELD` は非公開の held ディレクトリ、同じ親に grading.json がある。生成プロセスへテストを渡さない。テストがない場合にも、公開例の生産・再検査および保存済み台帳の集計は可能。

```sh
python3 -I -B grade_e4.py examples/e4/main "$HELD" "$work/main/plant/runs" "$work/main/scores.json"
python3 -I -B audit_e4.py "$work/main"
python3 -I -B grade_e4.py examples/e4/main "$HELD" "$work/post/plant/runs" "$work/post/scores.json"
python3 -I -B audit_e4.py "$work/post"
python3 -I -B grade_e4.py examples/e4/main "$HELD" "$work/probe/plant/runs" "$work/probe/scores.json"
for suite in discovery holdout; do
  public=examples/e4/holdout
  if test "$suite" = discovery; then public=examples/e4/main; fi
  for mode in prefix-v1 bound-v2; do
    dir="$work/$suite/$mode"
    python3 -I -B grade_e4.py "$public" "$HELD" "$dir/plant/runs" "$dir/scores.json"
    python3 -I -B audit_e4.py "$dir"
  done
done
```

作業領域に生産時の台帳と測定値をまとめて保存する場合は `python3 -B preserve_e4.py "$work/main" "$work/retained"` を使う。実注文の仕様・応答・不合格版も入るため、保管領域を限定する。

出荷後の個別台帳再検証には各試験時のソースを使う。本比較は `6188402`、改善試験の生産モジュールは `8aadba6`。採用後の確認も後者と同一の生産モジュールで、事後評価のドライバは `7d8c86d` に固定した。`ledgers.zip` 内の注文フォルダを同名のまま別の空領域 `.cpe/runs/` に置き、元の添付と `verify` を使用する。比較のAは生産用CLIの検証対象外。試行ごとに elapsed_ns、ログとmanifestは変わる。

過去の事例は添付だけで再検査できる。全履歴を含むクローンで `python3 -B replay_e4.py` を実行する。ZIPだけの環境では `audit_e4.py` で個別の再集計ができる。外部採点用資料を除く回帰は次の手順で確認できる。保全業務の元添付は従来の非公開保管品を使う。

```sh
sh e3_reproduce.sh "$work/legacy" /path/to/D01.zip cpe-e4-v1
python3 -I -B audit_e3.py records/e3
```

## 別工程での配備と復帰

1. 配備前に現行ルーター、版、履歴・ラッチの対応表を保全。E4と旧版のコード、作業領域、ログ、モデルを分ける。外側で専用アカウント、同時起動制限、メモリ・CPU・全体時間の監督と外部通信遮断を適用する。1注文の100秒は推論初期化後の生産予算で、サービスの応答保証ではない。
2. スモークテストと旧版の回帰を実施し、履歴・停止時の遮断・検査対象を確認する。配備承認を受けた後だけ、対応する新規発注に限定して有効化する。試験中の不良流出と時間超過を運用の許容値に読み替えない。
3. 問題があれば新規振分けを止め、E4専用領域で `python3 -B -m cpe stop` と `python3 -B -m cpe status` を実行。許可済みの純粋計算は境界まで継続し得る。未確定物を隔離し、既存のルーターと元のデータ領域に戻す。E4の未完了注文をE3へ転用しない。
4. `cpe-e3-v1`（9130b46）を別の空領域に展開し、元デモ添付で `sh e2_reproduce.sh /path/to/source.zip` を実行する。過去台帳を上書きしない。E4を再開する場合は原因解消後に管理者が同じ専用領域で `python3 -B -m cpe resume` を実行する。
