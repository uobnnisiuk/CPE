# E10　実装境界、設置、再現と切戻し

[設計の根拠](e10-research.md) · [試験前の条件](e10-protocol.md) · [独立評価](e10-grading.md) · [結果と採否](e10.md) · [検査記録](../records/e10/README.md)

## 変更した責務と維持した権限

| 論理構成 | 受け渡すものと権限 |
|---|---|
| L4・GOV | 信頼済みワーカーの設置者が設備・方式・追加の検査契約を設定。注文と契約を起動前と受付時に照合。途中の差替え、権限外操作、停止中の進行を拒否 |
| L3・G1 | [受注](../cpe/generative/runtime.py)時に従来の外部APIか既存の関数契約を検査。追加条件の適用時は検査契約と対象注文の指紋、全検査の版と数を記録。仕様・公開例は元のまま保持 |
| L3・G2 | [計画の承認](../cpe/generative/planning.py)に続き、独立に算出した追加条件をQA工程に固定。生成側が承認した内容を変更できない。新しい生成方式は外部APIを指定する単工程に限定 |
| L2 | 既存の承認順、依存確認、停止と上申を維持。検査例の派生やプラグイン選択は行わない |
| L1 | [生成環境と品質改善](../cpe/generative/workflow.py)。literal は簡潔な作業契約で小さい有限領域の直接計算を促す。式を使う formula は[専用アダプタ](../cpe/generative/formula.py)で宣言済みの出力キーに応答を対応付ける。修復は元の例に対するE5の判定に従う |
| L0・XRI | 既存のCPU推論、JSON Schema、設備照合と計量、通信異常の復旧を使用。署名、許可操作、入力保持、型、値の検査は従来の隔離ワーカーで実行 |
| QA | [relations](../cpe/generative/relations.py) で追加例を再構築し、出荷予定ZIP内のコードを元の全例と追加例で検査。候補から期待値を採取しない。出荷の承認側も検査集合と対象版を再計算する |
| G3・DB・出荷 | 生産物の由来を検査証跡に対応付け、独立合格、証跡の確定、ゲート、許可、提供を分ける。QA不合格なら失敗証跡を保存し提供を拒否。[再検証](../cpe/generative/verify.py)にも同じ入力と検査契約が必要 |
| IMP | [集計](../results_e10.py)、[式の失敗分析](../diagnose_e10.py)、[QA試験](../qa_e10.py)は生産外。許可を出さず、本番の設定や基準を自動更新しない |

上位が管理する受入条件は判定の基準である。実際の試行経路と費用は events.jsonl と summary.json へ、成果物の参照はG3へ保存する。E9で保持していた初期応答・失敗時の履歴も残る。実行中の工程書換え、別設備への無断の切替、検査結果の転用を行わない。

## 設置方法

[E9と同じ前提](e9-service.md)で専用の隔離されたLinux環境を使う。Python 3.12または3.14、libseccomp、x86-64、オフライン推論。重みとサーバーは既存の検証済み配布物を使う。[版・指紋・ライセンス](e9-sources.md)は変わらない。新規のPython依存はない。E7・E8の任意プラグインの再生のみ[以前の環境](e8-service.md)が必要。

1. 信頼されたシェルで E4_SERVER と E9_Q40 に各ファイルの絶対パスを設定する。独立ワーカーの CPE_GENERATIVE_LINE を `q40/literal` にすると直接計算、`q40/whole` にするとE9推奨、`q40/formula` は研究用。環境変数未設定時は従来の3Bで E4_MODEL が必要。外部APIの形式を変えず、従来の発注UIや履歴はそのまま使用できる。既存の functions や決定的業務を新方式へ転送しない。
2. 追加検査が必要な場合に限り、設置者が読取り専用にした承認済みファイルの絶対パスを CPE_QA_CONTRACT に設定する。発注や推論結果からパスを組み立てない。同じファイルを照合にも使う。環境変数を空文字にすると拒否される。1台のワーカーは一つの指定対象だけに使い、適用先の選別は信頼済みの設置側で行う。
3. 保護対象への配備前には本番と別の作業領域、資源枠、停止操作、ログ保管、検査能力を確認する。今回の研究では本番への配備・自動移行を行っていない。

既知注文を使った例。新しい作業領域で実行する。拒否時の終了コードは2で、製品を提供しない。

```sh
set -eu
src=$PWD
work=$(mktemp -d)
export PYTHONPATH="$src"
export CPE_GENERATIVE_LINE=q40/literal
export CPE_QA_CONTRACT="$src/examples/e10/qa/harbor.json"
order="$src/examples/e9/final/harbor.json"
(
  cd "$work"
  python3 -B -m cpe.generative submit trial --attachment "$order"
  python3 -B -m cpe.generative verify trial --attachment "$order"
)
```

## 検査の情報契約

[例](../examples/e10/qa/harbor.json)は `relations/1`。attachment は発注ファイルそのものの SHA-256。policy.arg で対象のリスト引数を識別し、ops に repeat を一つだけ指定する。入力列の間に separator を一つ置き、同じ列を2回連結する。各整数出力は明示した sum（元の期待値の2倍）または max（同じ期待値）の法則に従う。ほかの入力は変えない。各追加例を既存の検査例の後に一度だけ置く。矛盾・欄の欠落・実質的な追加ゼロ・件数やサイズ超過を拒否する。上限は追加後も20例、既存の発注サイズ上限を維持する。

設置側は変換後も仕様の定義域に収まり、すべての欄で関係が成り立つことを事前に確認する。たとえば中立値の挿入が件数に影響する場合や、重複を除く合計には適用できない。例への整合だけから規則を推定しない。ハッシュは一致を調べるためのもので、設置者の本人確認は作業領域の権限管理に依存する。規則を承認した注文の拒否後に規則を外して同じ受入として出荷してはならない。

## 実装を交換する場合

* L1を追加するときは [plugins](../cpe/generative/plugins.py) にID、版、許可と適用範囲を登録する。受付、作業指令の組立、[履歴の再構築](../cpe/generative/history.py)、CLIの許可範囲を対応させる。モデル側で契約、ツール、予算を選ばせない。formula の文字列はすべて未信頼データとして扱い、組立後も隔離した検査器だけで実行する。
* 新しい検査法則には独立した版とスキーマ、元の全例の保持、契約の矛盾・改変・不足、既知の誤品と良品の対比較が必要になる。検査器と生成器は別に変更できる。現在の追加検査は1回のQA設備呼出内で検査数を増やす。早期失敗で実行されなかった例を合格に数えない。
* 実験の実行器 line_e10.py は承認済みの研究条件だけで動かす。追加検査の環境変数がある場合は拒否する。通常の発注には上述のワーカーCLIを使う。

## 監査と追試

履歴とタグを含む信頼された作業コピーを使う。公開検証は次のとおり。既存研究用の任意パッケージは環境に応じて用意する。

```sh
python3 -B -m unittest discover -s tests
python3 -B audit_e9.py
python3 -B audit_e10.py
python3 -B qa_e10.py
python3 -B diagnose_e10.py
python3 -B audit_series_e10.py
```

保存応答の再生には新しい実推論は含まれない。別保管の採点が可能な場合は `python3 -B audit_e10.py --held "$E9_HELD" "$E10_HELD"` で初版と出荷版を再採点する。非公開の期待値、操業注文、原始台帳は公開正本に含めない。

再測定の例。既知2件は 5a42d38、最終4件は 59e73a0 の別作業コピーで測定した。実行スクリプトは各版のものを使う。採点は推論と分離し各群封印後に行う。検査契約を外す操作は追加検査を要しない事前固定の試験だけに限定する。次の例はその専用環境で実行する。

```sh
set -eu
root=$(mktemp -d)
git worktree add -q --detach "$root/lab" 5a42d38
git worktree add -q --detach "$root/main" 59e73a0
for arm in literal formula; do
  (cd "$root/lab" && python3 -B line_e10.py "$root/try-$arm" "$arm" known)
done
for arm in whole literal; do
  (cd "$root/main" && python3 -B line_e10.py "$root/main-$arm" "$arm" final)
done
for arm in literal formula; do
  d="$root/try-$arm"
  python3 -B grade_pilot_e10.py "$d/runs" "$E9_HELD" "$d/grade.json"
done
for arm in whole literal; do
  d="$root/main-$arm"
  python3 -I -B grade_e10.py "$d/runs" "$E10_HELD" "$d/grade.json"
done
python3 -B -c 'from pathlib import Path; import sys, results_e10; print(results_e10.results(Path(sys.argv[1])))' "$root"
```

結果は別実験として保存する。確率的応答、計算機負荷、時計と通信期限により結果は変わり得る。応答保管庫と確認済み製品の上書きは不要。E1〜E8の追試は[E9の回帰手順](e9-service.md)を引き継ぐ。

## 追加探索だけを再現する場合

[追加条件](e10-followup.md)に従い、主比較の後に1設定だけ試した。公開の照合は上記の audit_series_e10.py、非公開例を含む再採点は `python3 -B audit_series_e10.py --held "$E10_HELD"` を使う。実機での再測定には、次のように当時の履歴を切り出す。E9と同じく検証済みの重みとサーバーを設定し、追加検査の指定がない専用環境で行う。出荷判定を要する注文には使用しない。

```sh
set -eu
root=$(mktemp -d)
git worktree add -q --detach "$root/follow" a295911
(
  cd "$root/follow"
  python3 -B - "$root/series" <<'END'
from pathlib import Path
import sys
from line_e9 import offline, run
from line_e10 import sources
sys.addaudithook(offline)
run(Path(sys.argv[1]), "q40", [(k, p) for k, p in sources("final") if k != "canvas"], "series")
END
)
python3 -B grade_series_e10.py "$root/series/runs" "$E10_HELD" "$root/series/grade.json"
```

## 復帰

新規受付を止め未確定の台帳を隔離する。追加検査の必要な注文を旧方式で受け付けない。E9への完全な復帰は次のように独立領域で行う。

```sh
root=$(mktemp -d)
git worktree add --detach "$root/e9" cpe-e9-v1
(
  cd "$root/e9"
  python3 -B audit_e9.py
  python3 -B -m unittest discover -s tests
)
```

新規注文にはE9専用ワーカーを使う。E10の許可や検査証跡を再利用しない。過去の記録は生産時の版で照合する。
