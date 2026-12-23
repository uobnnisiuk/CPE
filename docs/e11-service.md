# E11　設置・再生・切戻し

[論理構成](design.md) ／ [前版の設備条件と追加QA](e10-service.md) ／ [試験条件](e11-protocol.md) ／ [独立評価](e11-grading.md)

| 責務 | 変更範囲と権限 |
|---|---|
| L4・GOV | 設置側が作業開始前に設備と方式を指定。従来の停止・発注単位の上限と検査要件を維持 |
| L3・G1/G2 | 外部関数を受け付け、入出力・必須検査を固定。承認するプラグインの能力と版を記録。追加選択肢は単工程、bound-v2、E5標準の修復制御に限定 |
| L2 | 工程の委譲と障害上申を維持。未承認の分割や別設備への切替を許さない |
| L1 | [Harness](../cpe/generative/workflow.py) が例・指示・前回案の範囲を決定。[公開検査の欄別診断](../cpe/generative/software.py) は最初の5不一致まで。欄の一部が合っても合格しない |
| L0・XRI | [固定の復号条件](../cpe/generative/llama.py) をローカル設備に渡す。注文から文法を読まない。試行・復旧・トークンは注文全体に課す |
| QA・G3・出荷 | 独立した隔離プロセスと出荷許可を維持。[台帳の照合](../cpe/generative/verify.py) では XRIの発受信順、各呼出時間の合計、独立検査の宛先、工程名、製品版、ゲート・許可・出荷の連鎖を検証する |
| IMP | [選抜と再実行](../audit_e11.py) は生産側から分離。採点器・非公開データは生成環境に渡さない。研究結果で本番を直接変更しない |

## 設置

E9・E10と同じ隔離Linux環境、CPU4スレッド、1スロットのローカル推論。[版・入手元・ライセンス](e9-sources.md)を参照。既存の E4_SERVER と E9_Q40 に照合済みバイナリ・GGUFの絶対パスを指定する。新たな依存や外部通信はない。試験した機器は Qwen3-4B-Instruct-2507 Q4_0 と llama.cpp b7100。利用者が設備を指定できるHTTP APIは追加していない。

```sh
set -eu
src=$PWD
work=$(mktemp -d)
export PYTHONPATH="$src"
export CPE_GENERATIVE_LINE=q40/plain
order="$src/examples/e11/final/basket.json"
(
  cd "$work"
  python3 -B -m cpe.generative submit order1 --attachment "$order"
  python3 -B -m cpe.generative verify order1 --attachment "$order"
)
```

例は追加法則を必要としない独立ワーカーで行う。承認済みの CPE_QA_CONTRACT が必要な注文にはそのまま適用する。法則が一致しないときの設定解除や自動再発注は禁止。plain と example は # を使わないPythonコード向け。コメントや # を含む結果が必要な仕事には使わない。flow は実験時の履歴のみ。選択と証跡は [plugins](../cpe/generative/plugins.py) の登録、workflow の命令組立、history の再構成、CLIと受注側で共通の適用範囲を使う。新たな生成制約は設備側の許可リストに登録し、既存の識別子を再解釈しない。

## 再検証と再測定

履歴・タグを含むコピーで実施する。検査用ワーカーは x86-64 Linux、libseccomp、Python 3.12または3.14を必要とする。E7・E8の任意依存は以前の専用環境で実行する。

```sh
python3 -B -m unittest discover -s tests
python3 -B audit_e11.py
python3 -B audit_e10.py
python3 -B previous_e11.py
```

公開照合は保存した推論応答を同じ指令と上限にだけ供給し、各実験時のコードで検査と制御を再実行する。deadline は記録にある末尾の応答タイムアウトと実測100秒への到達を条件に再現する。壁時計は再測定しない。旧版の全ハッシュ比較は旧タグで行い、新版との比較ではソースの版が変わるため、製品バイト・検査対象・検査結果・ゲート有無・トークンを照合する。採点原票の保管者は `python3 -B audit_e11.py --held "$E10_HELD" "$E11_HELD"` で再採点できる。

実機での再測定には未使用の出力先を使う。設定選抜は既知4件を全方式で封印・独立採点した後に行い、新規4件は両群とも封印してから採点する。試行間に注文を差し替えない。過去の実測は更新しない。

```sh
set -eu
out=$(mktemp -d)
git worktree add -q --detach "$out/flow-src" 6a3e10b
git worktree add -q --detach "$out/plain-src" b2ec507
git worktree add -q --detach "$out/example-src" 19682b4
for mode in flow plain example; do
  (cd "$out/$mode-src" && python3 -B line_e11.py "$out/$mode" "$mode" screen)
  python3 -I -B grade_e10.py "$out/$mode/runs" "$E10_HELD" "$out/$mode/grade.json"
done
choice=$(python3 -B -c 'import sys, audit_e11 as a; print(a.select(a.Path(sys.argv[1]))[0])' "$out")
(
  cd "$out/example-src"
  python3 -B line_e11.py "$out/baseline" literal confirm
  python3 -B line_e11.py "$out/candidate" "$choice" confirm
)
for mode in baseline candidate; do
  python3 -I -B grade_e11.py "$out/$mode/runs" "$E11_HELD" "$out/$mode/grade.json"
done
python3 -B -c 'import sys, audit_e11 as a; print(a.results(a.Path(sys.argv[1])))' "$out"
```

確率的応答と実行負荷で結果は変わる。再現に使った作業コピーは記録を外に保管した後、git worktree remove で個別に外す。

## 切戻し

新規受付を止め、未確定の仕事を隔離する。旧版を `git worktree add --detach ../cpe-e10 cpe-e10-v1` で独立配置し、そのディレクトリで `python3 -B audit_e10.py` と `python3 -B qa_e10.py` を通す。旧設定の専用ワーカーで新しいIDを採番する。E11だけの契約・許可や確定前の仕掛品を流用しない。本番設定の変更は別工程。
