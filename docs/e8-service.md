# E8　設置・評価・切戻し

## 1　隔離環境と依存

E7標準の運転にはDSPy不要。E8候補は設置側で明示する研究設定。Linux x86-64、libseccomp.so.2、POSIXロックと同一ファイルシステム内の確定処理を使う。[E4の設置条件](e4-service.md)と[E7の運用境界](e7-service.md)を維持する。全履歴とタグを含む信頼済み作業コピーで行う。監査は過去の版のコードも復元して使う。

実機推論はCPython 3.12.3。3.14.11でも隔離した別環境でオフライン導入、依存、全単体試験、E8の公開再生を確認した。3.14.1はE7のNetworkXが除外している。本番OSとサービスの組合せは未試験。

次の例では WHEELS に[固定した配布物](e8-dependency.md)とE7の2件を事前搬入する。各Python版のABIに合わせる。ユーザー設定や認証情報のない新規ワーカーを使い、利用するローカル設備以外への通信を遮断する。HOME の変更は作業用シェル内に限る。

```sh
set -eu
work=$(mktemp -d)
python3 -m venv "$work/env"
py="$work/env/bin/python"
export HOME="$work/home" DSPY_CACHEDIR="$work/cache"
export LITELLM_LOCAL_MODEL_COST_MAP=True DSPY_SANDBOX_CACHE=0
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
unset LITELLM_MODEL_COST_MAP_URL
mkdir -p "$HOME" "$DSPY_CACHEDIR"
"$py" -m pip --disable-pip-version-check install --no-index --find-links "$WHEELS" \
  --only-binary=:all: --require-hashes -r requirements-e8.txt -r requirements-e7.txt
"$py" -m pip check
"$py" -BEs probe_e8.py
"$py" -B -m unittest discover -s tests -v
"$py" -B audit_e8.py
"$py" -B previous_e8.py
"$py" -B contribution_e8.py >"$work/contribution.json"
cmp "$work/contribution.json" records/e8/contribution.json
```

公開再生では保存した応答を使う。生成コードは隔離検査器の中でのみ実行する。非公開例による再採点は採点保管者が別環境で `"$py" -B audit_e8.py --held "$HELD_DIR"` を使用する。固定した grading.json が親に必要。[採点手順](e8-grading.md)参照。公開版から非公開テストの正解を復元できない。

## 2　設置側の選択と実機発注

E4_MODEL と E4_SERVER は[E4のSHA-256](e4-service.md)に合致するローカルファイルを絶対パスで指定する。以下は試験注文をCPEで生成・検証する例。自分で起動した一時サーバーだけを終了する。

```sh
"$py" -B - "$work/line" <<'PY'
from pathlib import Path
import sys
from compare_e8 import offline
from cpe.plant import Plant, decode, read
from cpe.generative.llama import Local
from cpe.generative.plugins import Selection
from cpe.generative.runtime import submit
from cpe.generative.verify import verify

sys.addaudithook(offline)
src = Path("examples/e8/final/acorn.json")
request = decode(read(src))["request"]
store = Plant(Path(sys.argv[1]))
choice = Selection(optimizer="sample")
with Local() as model:
    result = submit(store, "sample-order", request, src, model, 71,
                    route="single", selection=choice)
print(result["status"], result["reason"])
if result["status"] == "Delivered":
    print(verify(store.lookup("sample-order"), src, request))
PY
```

* sample は調整2案の中で選抜された比較設定。N=3、実温度0.35、0.8、0.35。guide は `Selection(optimizer="guide")` で最初の2案を比較し、必要な場合だけ3回目に指摘を返す。いずれも[限定した作業契約](e8-plugin.md)にのみ適用する。汎用の推奨温度は得られていない。
* UI・発注本文・添付・生産方針・履歴・成果物名は従来どおり。利用者から選択値やライブラリパスを受け取らない。設置側が対応業務と版を照合してから別ワーカーへ流す。本版は研究用で、本番はE6を継続する。
* 停止と再開は[E4の手順](e4-service.md)に従う。処理中に版を変えない。不適合、判定不能、未確定、上限到達時は提供せず、台帳を保全する。既存注文の許可を引き継がない。

## 3　研究の追試

全実行を新規ディレクトリに置く。履歴上の計測時点は順に `896c85b`、`834b8ba`、`ab01d2f`、`9cfebf1`、`39062ef`。当時の入力版を調べるときは各コミットを別の作業コピーで展開する。以下は停止経路を修正した完成版での新規の追試。実時間や確率的な応答の一致は前提にしない。

```sh
"$py" -B pilot_e8.py "$work/calibration"
"$py" -B external_e8.py "$work/original"
"$py" -B bench_e8.py "$work/search"
"$py" -B compare_e8.py "$work/final"
"$py" -B release_e8.py "$work/release" "$work/release.zip"
```

compare_e8 は本比較の選抜設定を固定しており、追試の順位で自動選び直しをしない。release_e8 は既知製品の内容一致も確認する厳格な回帰試験で、独立比較の採点条件とは異なる。実操業事例は保管者のみ `"$py" -B direct_e8.py "$RUN" "$ATTACHMENT" "$work/paired"` で実行する。入力や生成物を公開しない。

推論を終了して採点側に封印済みの final を移し、以下を実行する。採点保管者以外は公開再生を利用する。

```sh
for arm in standard external integrated; do
  d="$work/final/$arm"
  "$py" -I -B grade_e8.py "$d/runs" "$HELD_DIR" "$d/grade.json"
done
"$py" -B results_e8.py "$work/final" >"$work/results.json"
mkdir "$work/published"
"$py" -B pack_e8.py "$work" "$work/published"
```

## 4　回帰・復帰

```sh
sh e3_reproduce.sh "$work/prior" "$D01_INPUT" HEAD
"$py" -I -B verify_worker_e5.py
"$py" -B replay_e4.py
"$py" -B replay_e5.py
"$py" -B audit_e6.py
git worktree add --detach "$work/e7" cpe-e7-v1
(
  cd "$work/e7"
  git rev-parse HEAD
  "$py" -B audit_e7.py
  "$py" -B recheck_e7.py
  "$py" -B -m unittest discover -s tests
)
```

D01_INPUT は保管中の元ZIP。旧監査の実行時は各版の設置条件を確認する。E8内で標準に戻すには新規注文で selection と route を省略する。版全体の切戻しは新規受付を止め、未確定分を隔離してから別領域の E7 `c410cae` に設置側の起動先を戻す。既存の台帳は生成版で検証する。既存の本番 E6 `e2332cf` の配備やデータ移行はこの手順に含めない。

更新時はロック・許諾・ソース再照合、停止試験、既知課題の再生から始める。設定変更の効果を判断する際は今回の4題を既知扱いとし、新しい比較課題と採否規則を事前固定する。
