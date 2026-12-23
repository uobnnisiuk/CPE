# E7　再現試験・設置・切戻し

## 開発環境

Linux x86-64、libseccomp.so.2、POSIXロック、信頼済みの全履歴とタグを含む作業コピーを使う。実推論はCPython 3.12.3で行った。EVOへの配備、既存設備の設定変更は行っていない。標準構成は外部パッケージなしで使用できる。比較の再生と研究設定には[固定依存](../requirements-e7.txt)を導入する。NetworkX 3.7 は Python 3.14.1 を除外している。

```sh
set -eu
work=$(mktemp -d)
python3 -m venv "$work/env"
py="$work/env/bin/python"
"$py" -m pip --disable-pip-version-check install --only-binary=:all: --no-deps --require-hashes -r requirements-e7.txt
"$py" -m pip check
"$py" -BEs probe_e7.py
"$py" -B -m unittest discover -s tests -v
"$py" -B audit_e7.py
"$py" -B recheck_e7.py
```

外部通信を禁止する設置先は承認済みwheelを事前搬入し、install に `--no-index --find-links "$WHEELS"` を加える。ユーザーサイトや他のバックエンドを混ぜない。監査用スクリプトは固定コミットのコードを復元して実行するため、信頼できる正本でのみ使う。ZIP単独にはGitの履歴がない。

audit は比較当時の実装とE6原版で応答・公開検査を再生し、台帳、呼出、費用、公開採点、非公開採点の整合を照合する。recheck は集計を再構築し、最終実装で指示・応答、候補、検査、修復、工程と出荷を再照合する。実時間とそれに依存するハッシュ、ソースの異なる版の入力ハッシュは比較から外す。過去の実推論と再生を合算しない。

採点保管者は別環境でE6とE7の非公開検査を再実行できる。それぞれ親ディレクトリに固定した grading.json が必要。公開版には非公開例も実操業の注文も含めない。

```sh
"$py" -B recheck_e7.py --held "$E6_HELD" "$E7_HELD"
```

## 実機を使う場合

[モデルとサーバーの入手・照合](e4-service.md) と [E6の発注契約](e6-service.md) を維持する。E4_MODEL と E4_SERVER に固定済みのローカルファイルを設定する。別プロセスで専用の一時ポートと鍵を用いる。既存サービスの推論ポートを使用しない。

以下は隔離した設置側からL2だけを交換する例。注文本文、添付、policy、履歴、提供名のUI契約に変更なし。サービスの利用者へ selection や route を公開しない。標準に戻す場合は selection を省略し、新しい注文を開始する。設計方式まで既定に戻す場合は route も省略する。

```sh
"$py" -B - "$work/line" <<'PY'
from pathlib import Path
import sys
from cpe.plant import Plant, decode, read
from cpe.generative.llama import Local
from cpe.generative.plugins import Selection
from cpe.generative.runtime import submit
from cpe.generative.verify import verify

src = Path("examples/e6/external/quartz.json")
query = decode(read(src))["request"]
plant = Plant(Path(sys.argv[1]))
choice = Selection(graph="networkx")
with Local() as model:
    result = submit(plant, "test-e7", query, src, model, seed=71,
                    route="partition", selection=choice)
print(result)
if result["status"] == "Delivered":
    print(verify(plant.lookup("test-e7"), src, query))
PY
```

品質Loopだけなら `Selection(optimizer="field")`、Harnessだけなら `Selection(harness="aider")` とする。比較ではこの2方式を単工程で試した。設置前に[適合確認と交換手順](e7-plugins.md)を参照する。

## 全件を新しく生産する場合

比較コードは 8fc2e97、制御境界を追加照合した既知回帰は 26b469b。新たな空の領域で実行し、上書きしない。試験ごとの応答・所要時間には揺らぎがある。

```sh
git clone --no-local -q . "$work/trial"
(
    cd "$work/trial"
    git checkout --detach -q 8fc2e97
    "$py" -B compare_e7.py "$work/new"
    git checkout --detach -q 26b469b
    "$py" -B release_e7.py "$work/known"
)
```

両方の推論設備が終了してから別の採点環境で次を実行する。新しい結果は別保管し、固定済みの比較記録と混ぜない。

```sh
for arm in standard field edit serial networkx
do
    d="$work/new/$arm"
    "$py" -I -B grade_e7.py "$d/runs" "$E7_HELD" "$d/grade.json"
done
"$py" -B results_e7.py "$work/new" > "$work/metrics.json"
"$py" -B - "$work/known" "$E6_HELD" <<'PY'
from pathlib import Path
import sys
from recheck_e7 import grade_release
folder, held = map(Path, sys.argv[1:])
grade_release(folder/"runs", held, folder/"grade.json")
PY
```

直接修復は保管者限定。独立のクローンを d507bf2 に固定し、原本検査後に `"$py" -B checkpoint_e7.py "$SEALED_RUN" "$ATTACHMENT" "$NEW_CONFIDENTIAL_DIR"` を実行する。出力、標準出力、原本は非公開とし、実行履歴から本番台帳への書戻しや出荷を行わない。

## 配備・復帰

1. 配備は承認後の別工程。既存サービスに接続せず、タグを並列の新しい作業コピーへ復元し、実際のPython小版、依存、停止、隔離検査、ロック、容量、試験用注文、verify を確認する。最初は標準設定。候補の自動有効化を禁止する。
2. サービスに切替機構を設ける場合は受付を止めて旧注文の完了を待つ。旧台帳と環境を読取専用で保管する。新プロセスと新しい状態領域の組を切り替える。旧IDの再使用、未確定物や出荷許可のコピー、処理中の差替えはしない。
3. 復帰時も受付を止め、E7の未完了は隔離する。既存E6の環境・台帳を組で戻す。旧注文は旧版で照合し、新しい注文には新しいIDを使う。切戻しの演習は別クローンで実施した。

```sh
git clone --no-local -q . "$work/rollback"
(
    cd "$work/rollback"
    git checkout --detach -q cpe-e6-v1
    test "$(git rev-parse HEAD)" = e2332cf5a86ba25c690773b8759794ce37ced69e
    python3 -B audit_e6.py
    python3 -B recheck_e6.py
    sh e2_reproduce.sh "$D01_ZIP"
)
```

最後の行は保管者がD01の原入力への絶対パスを指定する。[E1～E3の回帰手順](e3-service.md) も継続利用できる。
