# E3 内部契約と部品交換

[図面対応](design.md) · [検証と採否](e3.md) · [サービス移行](e3-service.md)

## 責務と情報の流れ

注文の入口は [runtime.submit](../cpe/orders/runtime.py)。E1 の開発票は [line.run](../cpe/line.py)。共通の Plant、Ledger、Guard、L4、設備選択を使う。E1固有の差分再利用、正解照合、改善実験は従来の制御経路に残す。新しい業務は orders 側へ接続する。

| 境界 | 渡すもの | 返すものと拒否条件 |
|---|---|---|
| 要求→L3 | 要求文字列、検証済み添付の名前とUTF-8本文 | catalog の recognize が一意に解釈した kind、products、入力役割、業務パラメータ。受入条件は別の acceptance から取得。未対応・曖昧・不明な追加条件は拒否 |
| L3 設計器 | `design(contractのコピー)` | ノード名をキーとする device / deps / fields / attempts。device は論理操作。fields の @ は資料役割、$ は契約値、その他は固定値。qa は製品集合に依存する検査工程。検査2方式を各1回実行 |
| L3 検証器 | 提案、正規レシピ、目的、既使用量、適合設備照会 | 要求製品から逆に到達する作業だけを許す。操作・引数・先行辺・試行上限・業務範囲を全件照合し、有向閉路、余計な工程、検査欠落、未対応設備、予算超過を拒否。G2のゲート・検査方式・設備台帳は制御側で付与 |
| L2 実行順 | `choose_ready(tuple[str,...])` | 完了した親だけを持つ未着手ノードの一つ。G2.schedule は有効な基準順。実順序は work と events に保存。実行中・合格・停止を instance に分離 |
| L2→L1 | Work(node, operation, inputs, limit)、引数、局所検査、提案器 | inputs は引数列の版。提案器は `agent(work, choices, feedback)` で候補IDを一つ返す。実行権限や合格権限を持たない。確定した出力・実設備ID・呼出番号を返す |
| L1→L0 | 再照合した引数のコピー、承認済みの操作と設備 | 純粋計算結果。入力破壊を拒否。ローカル検査には結果と当該注文の先行結果のコピーを渡す。検査は書換え不可。受入条件は試行途中に変更しない |
| QA→L2 / Release | request、contract、files、products からなる同じ封筒 | 各結果は verdict、errors、checked の3項。Pass、空エラー、全製品を重複なく検査した場合だけ通す。判定不能や異常は出荷しない |
| L3→L4 / IMP | 受入状況、初回合格、工程試行・復旧・手直し・欠陥、CPU、経過、予算使用、失敗箇所、概要版 | 次回方針と分析対象。review には変更を適用する権限なし |

### ループと境界

* **Agent** は Work と候補から次の設備を提案し、契約と適合を再確認した上で結果を観測する。既定は登録順の決定的提案。E1 の推論付きループは既存の文脈拡張を使う。
* **Evaluator–Optimizer** は local が出力を拒否すると Rejected に原因を記録し、Repair で当該実装を除外する。同一入力を別のアルゴリズムで作り直し、同じ局所検査と最終独立検査を通す。最終QAによる不合格は修復対象外。
* **Recovery** は設備の TimeoutError を受けて失敗設備を除外する。作業上限は両ループ通算2回。原因の混在も上限を増やさない。不正原料は直ちに遮断。上限前に適合候補なしは Blocked、2回とも失敗した場合は Exhausted。再試行は工程の依存辺に追加しない。

## 実際に交換する

信頼するチェックアウトで未使用の作業領域を使う。例は、同じ支出集計の主設備と既定推論器を計画停止した実証条件を再現する。

```python
from pathlib import Path
from cpe.plant import Plant
from cpe.orders.engine import Controls
from cpe.orders.runtime import submit, verify

plant = Plant(Path("demo-e3"))
source = Path("examples/expense.csv")
request = "部門別に金額の合計をCSVで作成してください。"
settings = Controls(choose_ready=max, offline=frozenset({"sum-v1", "multinomial-nb-v1"}))
status = submit(plant, "trial", request, source, controls=settings)
if status["status"] == "Delivered":
    print(verify(plant.lookup("trial"), source, request))
else:
    print(status)
```

1. **工程設計器と実行器**。入口は [Controls](../cpe/orders/engine.py)。交換する引数だけを渡す。提案を [planning.validate](../cpe/orders/planning.py) から独立させる。任意の工程を許す仕組みはない。新しい経路が必要なら許可レシピと独立検証の変更を別にレビューする。[supervisor](../cpe/orders/supervisor.py) の選択方針だけを替える場合は G2 を変更しない。
2. **Harness と Loop**。操作選択を替える場合は agent を差し替える。入力バインドは [harness.arguments](../cpe/orders/harness.py)、失敗の分類と合格確定は execute。操作候補以外を返す提案、入力の書換え、停止、両試行の失敗を試す。Loop全体を自由に置換するAPIは設けていない。
3. **L0 / XRI**。[resources.py](../cpe/resources.py) の Device に実装版を含む一意ID、Need、許可役割、関数、容量・消費単位・可用性を登録。[alternatives.py](../cpe/orders/alternatives.py) が計算設備の例。Need は操作、種別、入出力規約、品質、独立性区分。Bank が能力・品質・資源・権限・独立性・可用性を照合し、Guard が停止、期限、入力版、呼出予算を確認する。現行の単位は1呼出。特性は設置時に試験した静的宣言で、品質の自動推定機能はない。
4. **推論器**。[equipment.core_devices](../cpe/equipment.py) で構築し、XRI には Bank を渡す。infer は役割と1〜402文字から label、known、margin を返す。役割別語彙と数値の範囲を検証。indexed-nb-v1 は同じ分類器の対数表を事前計算し、注文の L4・L3 用に限定した。E1 の L1 に代入するには再利用キー、検証器の許可設備、スコア意味の再評価が必要。異種モデルを既存の余裕度閾値に無条件で接続しない。
5. **業務と QA**。[catalog](../cpe/orders/catalog.py) に業務を登録。認識・受入・レシピ・TOOLS・local を実装し、[元資料検査](../cpe/orders/inspector.py) と [条件検査](../cpe/orders/properties.py) 側の対応を別に用意。方式自体を追加する場合は planning.METHODS、QA設備、evidenceの必須項目、Release、trace、再検証と負例を一緒に更新する。審査未対応は Inconclusive 又は Blocked。人間や非決定的評価を必要とする業務の承認経路は将来設計であり、今は自動出荷できない。

## 版と追跡

識別はUTF-8のソート済みJSON（インデント2、末尾LF）または対象バイト列のSHA-256。G1 に目的・要求・方針・入力・ソース・検査器の版、G2 に G1 の参照・工程・基準順・制約、G3 に G2 の参照・合格した呼出ID・入出力・親と製品ハッシュ。instance は実行名に属する。合格済み親は同一実行中だけ利用する。失敗出力はG3へ登録せずログの試行と結ぶ。全注文をまたぐ共有可変状態は作らない。

`Generated → StageAccepted → Produced → Inspected → evidence保存・再読 → gate / ProductAccepted → permit / Permitted → Delivered`。Delivered は封印対象に含める提供記録であり、外部から取得可能になるのは封印・整合確認後のディレクトリ公開時。途中失敗の扱いは[移行手順](e3-service.md)を参照。再検証は記録に結び付いた実装を使用する。監査時だけの読取専用再計算は生産呼出と別計測。
