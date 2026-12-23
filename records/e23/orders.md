# E20〜E23 生産台帳索引

実験ごとに異なる注文を使用。良品は出荷と独立受入の両方が成立した製品。秒数は失敗分も含み、モデル起動・外部採点を除く。E22以降は確認処理を含む。「流出」は隔離研究内の独立受入不合格品で、使用禁止。質問番号は0始まり。版数は記録された演算グラフの数。

## [E20](../e20/README.md) の試験方式　不採用

### [clean](../e20/clean/traces.zip)　3/4件・96.505秒・111.91件/時

| 注文 | 初版合格 | 最終判定 | 質問 | 版数 | 推論 | トークン | 秒 |
|---|---|---|---:|---:|---:|---:|---:|
| [bulletin](../../examples/e20/bulletin.json) | × | Exhausted | — | — | 2 | 1555 | 53.832 |
| [gauge](../../examples/e20/gauge.json) | ○ | [合格](../e20/products/clean-gauge.zip) | — | — | 1 | 618 | 16.917 |
| [ledger](../../examples/e20/ledger.json) | ○ | [合格](../e20/products/clean-ledger.zip) | — | — | 1 | 559 | 13.906 |
| [parcel](../../examples/e20/parcel.json) | ○ | [合格](../e20/products/clean-parcel.zip) | — | — | 1 | 479 | 11.849 |

### [synthesis](../e20/synthesis/traces.zip)　1/4件・96.765秒・37.20件/時

| 注文 | 初版合格 | 最終判定 | 質問 | 版数 | 推論 | トークン | 秒 |
|---|---|---|---:|---:|---:|---:|---:|
| [bulletin](../../examples/e20/bulletin.json) | 未成立 | Blocked | — | — | 2 | 1367 | 29.497 |
| [gauge](../../examples/e20/gauge.json) | 未成立 | Blocked | — | — | 2 | 1354 | 29.009 |
| [ledger](../../examples/e20/ledger.json) | 未成立 | Blocked | — | — | 2 | 1301 | 27.361 |
| [parcel](../../examples/e20/parcel.json) | ○ | [合格](../e20/products/synthesis-parcel.zip) | — | 1 | 1 | 577 | 10.897 |

## [E21](../e21/README.md) の試験方式　選択肢

### [clean](../e21/clean/traces.zip)　2/4件・153.897秒・46.78件/時

| 注文 | 初版合格 | 最終判定 | 質問 | 版数 | 推論 | トークン | 秒 |
|---|---|---|---:|---:|---:|---:|---:|
| [folio](../../examples/e21/folio.json) | × | Exhausted | — | — | 2 | 1782 | 51.994 |
| [latency](../../examples/e21/latency.json) | × | [合格](../e21/products/clean-latency.zip) | — | — | 2 | 1472 | 41.907 |
| [restore](../../examples/e21/restore.json) | × | Exhausted | — | — | 2 | 1448 | 37.367 |
| [spectrum](../../examples/e21/spectrum.json) | ○ | [合格](../e21/products/clean-spectrum.zip) | — | — | 1 | 707 | 22.628 |

### [replan](../e21/replan/traces.zip)　2/4件・86.268秒・83.46件/時

| 注文 | 初版合格 | 最終判定 | 質問 | 版数 | 推論 | トークン | 秒 |
|---|---|---|---:|---:|---:|---:|---:|
| [folio](../../examples/e21/folio.json) | × | [合格](../e21/products/replan-folio.zip) | — | 2 | 2 | 1294 | 25.376 |
| [latency](../../examples/e21/latency.json) | 未成立 | Blocked | — | — | 1 | 644 | 12.956 |
| [restore](../../examples/e21/restore.json) | × | [合格](../e21/products/replan-restore.zip) | — | 2 | 2 | 1258 | 24.166 |
| [spectrum](../../examples/e21/spectrum.json) | 未成立 | Blocked | — | — | 1 | 828 | 23.770 |

### [synthesis](../e21/synthesis/traces.zip)　0/4件・97.051秒・0.00件/時

| 注文 | 初版合格 | 最終判定 | 質問 | 版数 | 推論 | トークン | 秒 |
|---|---|---|---:|---:|---:|---:|---:|
| [folio](../../examples/e21/folio.json) | × | Exhausted | — | 1 | 1 | 717 | 15.191 |
| [latency](../../examples/e21/latency.json) | 未成立 | Blocked | — | — | 2 | 1308 | 27.157 |
| [restore](../../examples/e21/restore.json) | × | Exhausted | — | 1 | 1 | 675 | 13.900 |
| [spectrum](../../examples/e21/spectrum.json) | 未成立 | Blocked | — | — | 2 | 1535 | 40.803 |

## [E22](../e22/README.md) の試験方式　不採用

### [active](../e22/active/traces.zip)　2/4件・38.973秒・184.75件/時

| 注文 | 初版合格 | 最終判定 | 質問 | 版数 | 推論 | トークン | 秒 |
|---|---|---|---:|---:|---:|---:|---:|
| [cycle](../../examples/e22/cycle.json) | × | **流出** | 3 | 1 | 1 | 539 | 10.013 |
| [offset](../../examples/e22/offset.json) | ○ | [合格](../e22/products/active-offset.zip) | 4 | 1 | 1 | 484 | 9.058 |
| [studio](../../examples/e22/studio.json) | ○ | [合格](../e22/products/active-studio.zip) | 0 | 1 | 1 | 482 | 9.007 |
| [triage](../../examples/e22/triage.json) | × | **流出** | 0 | 1 | 1 | 579 | 10.894 |

### [passive](../e22/passive/traces.zip)　2/4件・41.570秒・173.20件/時

| 注文 | 初版合格 | 最終判定 | 質問 | 版数 | 推論 | トークン | 秒 |
|---|---|---|---:|---:|---:|---:|---:|
| [cycle](../../examples/e22/cycle.json) | × | **流出** | 0 | 1 | 1 | 546 | 9.979 |
| [offset](../../examples/e22/offset.json) | ○ | [合格](../e22/products/passive-offset.zip) | 0 | 1 | 1 | 483 | 10.699 |
| [studio](../../examples/e22/studio.json) | ○ | [合格](../e22/products/passive-studio.zip) | 0 | 1 | 1 | 482 | 8.893 |
| [triage](../../examples/e22/triage.json) | × | **流出** | 0 | 1 | 1 | 579 | 11.999 |

## [E23](../e23/README.md) の試験方式　条件付き

### [active](../e23/active/traces.zip)　3/4件・37.999秒・284.22件/時

| 注文 | 初版合格 | 最終判定 | 質問 | 版数 | 推論 | トークン | 秒 |
|---|---|---|---:|---:|---:|---:|---:|
| [invoice](../../examples/e23/invoice.json) | ○ | [合格](../e23/products/active-invoice.zip) | 3 | 1 | 1 | 546 | 10.174 |
| [printshop](../../examples/e23/printshop.json) | ○ | [合格](../e23/products/active-printshop.zip) | 0 | 1 | 1 | 454 | 8.413 |
| [radio](../../examples/e23/radio.json) | ○ | [合格](../e23/products/active-radio.zip) | 3 | 1 | 1 | 485 | 8.508 |
| [route](../../examples/e23/route.json) | × | **流出** | 24 | 1 | 1 | 556 | 10.904 |

### [diverse](../e23/diverse/traces.zip)　4/4件・40.306秒・357.26件/時

| 注文 | 初版合格 | 最終判定 | 質問 | 版数 | 推論 | トークン | 秒 |
|---|---|---|---:|---:|---:|---:|---:|
| [invoice](../../examples/e23/invoice.json) | ○ | [合格](../e23/products/diverse-invoice.zip) | 3 | 1 | 1 | 546 | 10.683 |
| [printshop](../../examples/e23/printshop.json) | ○ | [合格](../e23/products/diverse-printshop.zip) | 1 | 1 | 1 | 454 | 7.974 |
| [radio](../../examples/e23/radio.json) | ○ | [合格](../e23/products/diverse-radio.zip) | 20 | 1 | 1 | 542 | 11.084 |
| [route](../../examples/e23/route.json) | ○ | [合格](../e23/products/diverse-route.zip) | 2 | 1 | 1 | 570 | 10.565 |

### 旧E22課題での探索のみ [diverse](../e23/exploration/diverse/traces.zip)　3/4件・41.575秒・259.77件/時

| 注文 | 初版合格 | 最終判定 | 質問 | 版数 | 推論 | トークン | 秒 |
|---|---|---|---:|---:|---:|---:|---:|
| [cycle](../../examples/e22/cycle.json) | × | **流出** | 11 | 1 | 1 | 540 | 10.585 |
| [offset](../../examples/e22/offset.json) | ○ | [合格](../e23/exploration/products/diverse-offset.zip) | 5 | 1 | 1 | 487 | 9.344 |
| [studio](../../examples/e22/studio.json) | ○ | [合格](../e23/exploration/products/diverse-studio.zip) | 0 | 1 | 1 | 482 | 9.245 |
| [triage](../../examples/e22/triage.json) | ○ | [合格](../e23/exploration/products/diverse-triage.zip) | 11 | 1 | 1 | 591 | 12.401 |
