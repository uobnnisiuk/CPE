# E6　再現、配備、E5への復帰

## 保存版と前提

[設備の入手元と照合](e4-service.md)、[E5の隔離条件](e5-service.md) を維持する。Gitの全履歴・全タグを持つ信頼済みの作業コピーを使う。Linux x86-64、CPython 3.12、libseccomp.so.2、POSIXロックを使用した。研究版は単一ワーカー。外部利用者にそのまま開放する運用は検証していない。既存サービス、推論ポート、共有キャッシュは使用しない。

### 保存記録をモデルなしで再検証

```sh
git rev-parse 'cpe-e5-v1^{commit}' 'cpe-e6-v1^{commit}'
python3 -B -m unittest discover -s tests -v
python3 -I -B verify_worker_e5.py
python3 -B replay_e4.py
python3 -B replay_e5.py
python3 -B historical_e6.py | cmp records/e6/history.json -
python3 -B audit_e6.py
python3 -B recheck_e6.py
```

audit は予備運転、E5対照と比較版の各ソースを一時領域に復元する。実際の指示、seed、上限を照合して保存応答を流し、隔離検査を実行。時間とそれに由来するハッシュを除いた台帳、判断、公開初版・最終版、出荷の有無を照合する。recheck は現行コードで再び同じ応答を検査し、出力、成否、使用量と集計表を照合する。再生は新しい実推論の成績に加えない。

公開情報では封印の照合と公開例の再検査まで可能。保管者は別の採点環境で各課題のJSONが入った2つのディレクトリとそれぞれの親の grading.json を使い、次を実施する。非公開の入力と期待値は出力しない。

```sh
python3 -B recheck_e6.py --held "$E4_HELD" "$E6_HELD"
```

### 実機と発注

```sh
export E4_MODEL=/path/to/qwen2.5-3b-instruct-q4_k_m.gguf
export E4_SERVER=/path/to/build/bin/llama-server
src=examples/e6/external/quartz.json
python3 -B -m cpe.generative submit demo-e6 --attachment "$src" --policy auto
python3 -B -m cpe.generative verify demo-e6 --attachment "$src"
```

[Local](../cpe/generative/llama.py) はモデル・サーバーのSHA-256を起動前に検査し、専用の一時ポートと鍵を使う。注文IDは未使用のものを指定。既存のCLI、任意の --request の完全一致、--policy、履歴の参照、提供ファイル名を維持。旧JSONの代わりに [interface形式](../examples/e6/external/quartz.json) も受け付ける。方式選択は信頼側の [runtime.submit](../cpe/generative/runtime.py) の route で行う。比較と同じ分割を単独で実行するには次を使う。

```sh
python3 -B - <<'PY'
from pathlib import Path
from cpe.plant import Plant, read, decode
from cpe.generative.llama import Local
from cpe.generative.runtime import submit
from cpe.generative.verify import verify

src = Path("examples/e6/external/quartz.json")
query = decode(read(src))["request"]
plant = Plant()
with Local() as model:
    row = submit(plant, "split-e6", query, src, model, seed=71, route="partition")
print(row)
if row["status"] == "Delivered":
    print(verify(plant.lookup("split-e6"), src, query))
PY
```

### 比較の新規実施

比較時の固定コードは 31b951a。残量と計画時間の測定を含む。次は独立した一時クローンで比較を再実行する手順。保存物を上書きしない。新しいCPU・ライブラリ・負荷や推論に伴う揺らぎにより、出力や時間が同一になる保証はない。

```sh
work=$(mktemp -d)
git clone -q --no-local . "$work/source"
(
  cd "$work/source"
  git checkout -q --detach 31b951a
  for suite in known specified external; do
    python3 -B compare_e6.py "$suite" "$work/$suite"
  done
)
```

実行終了後に試験出力を分離した採点側に移す。採点用の現行クローンから次を実行する。

```sh
for suite in known specified external; do
  held="$E6_HELD"
  if test "$suite" = known; then held="$E4_HELD"; fi
  for dest in "$work/$suite"/*; do
    python3 -I -B grade_e6.py "$suite" "$dest/runs" "$held" "$dest/grade.json"
  done
done
python3 -B results_e6.py "$work" > "$work/analysis.json"
python3 -B pack_e6.py "$work" "$work/archive"
```

アーカイブ用スクリプトはこの公開研究課題だけに使用する。実運用では入力、指示、応答が含まれる台帳を公開しない。予備運転の再現には 569f430、examples/e6/pilot.json、seed 71、route="partition" を用いる。

## 配備担当者向け

1. 今回の作業は研究区画で終了。本番導入は別決裁。E5のルーター、停止機構、履歴、作業領域を保持する。新規区画にコード、作業用アカウント、モデル、外向き通信遮断、ループバックのアクセス制御、CPU・メモリ・同時利用制限を準備する。上記の回帰と試験発注を先に行う。原添付を持つ保管者は `sh e3_reproduce.sh "$work/legacy" /path/to/D01.zip cpe-e6-v1` で既存業務も確認する。
2. 承認後、対象の新規ソフトウェア注文だけを専用領域に振り分ける。旧業務のルールはそのまま維持する。投稿者に方式・モデル・ツール・制御権限の上書きを許可しない。提出と検証が共に終了コード0で、Delivered と Verified、IDとrun、sha256とpackage、実物の版が一致する場合に限り `.cpe/runs/ID/delivery.zip` を提供。公開例の通過範囲を明示する。初回案や .pending は提供しない。
3. 復帰時は新規振分けを停止。専用領域の `python3 -B -m cpe stop` と `python3 -B -m cpe status` で停止を確認して未完了注文を隔離。別の空領域へ `git clone -q --no-local -b cpe-e5-v1 . "$work/e5"` で復元し、b8c09f8 と旧版テスト、replay_e5.py を確認する。旧形式をE5へ戻し、新形式は保留する。E6の履歴や出荷許可をE5へ転用しない。再投入には新しいIDを使う。
