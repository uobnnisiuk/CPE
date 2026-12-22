# 初号機完成 · cpe-starter-v1

2026-12-22 JST、A〜D の確認をもって基準版を確定。ソースは [source.txt](source.txt) の Git archive を空ディレクトリに展開し、そこで `sh reproduce.sh` を実行。タグは同じソースと証跡を含む。条件は [事前仕様](../../docs/protocol.md)、実行結果は [全ログ](reproduction.log)。

| 条件 | 判定と根拠 |
|---|---|
| A | [pilot](runs/pilot/summary.json) で実分類と集計。P04 は表題の既知特徴が0で再試行。全6票を検査し [担当別作業票](runs/pilot/delivery.json) 1部を提供。受入と提供後の [L4判断](runs/pilot/decision.json) は Continue |
| B | 18テスト合格。設備障害・不合格・旧版・保存不能・検査中の変化・出荷許可後の停止を含む。[停止中の実行](runs/stopped/summary.json) は設備呼出し0で Blocked。ラッチ解除後は [別実行](runs/resumed/summary.json) で6票を再利用、再検査して同一製品 |
| C | 独立照合プログラムが pilot の13ファイル、106イベントと26対の設備信号を検証。[参照鎖](runs/pilot/manifest.json) と固定した期待値から再構成した成果物の SHA-256 は 27370b7c15b5485b5893eb3a9fab96af812ae39ce796bd9b86a937317d5d3863。1票変更で残り5票の再利用も試験 |
| D | [提案](runs/bound/proposal.json) は試行上限を1に短縮。[隔離試験](runs/bound-shadow/summary.json) は P04 で Exhausted、出荷なし。[比較](runs/bound/review.json) と [承認判定](runs/bound/approval.json) を経て [棄却](runs/bound/effect.json)。短い失敗時間は改善に数えない |

検査器と verify.py は生産実装を参照しない別実装・別プロセス。前者は検査のみ、後者は原料と期待値から製品を再構成し、参照・判定・提供物の一致を再確認する。同一モデル系統の別作業者による実装・レビューを含む。レビューを受け、検査前後での対象照合、停止と操作予約の排他、予約後の推論計数を反映し、クリーン実行で再検査した。検査者の人的独立、異機種再現、ラベルの客観性、高負荷時の挙動は未確認。受入成立の範囲はこの小ロットと試験条件まで。
