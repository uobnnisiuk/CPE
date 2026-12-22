# E3 実験台帳

[採否と集計](../../docs/e3.md) · [再現](../../docs/e3-service.md)

* [条件](../../docs/e3-protocol.md) を375a132で固定。対照は8540af1、試験版はcb39c8a。[全38行](measurements.json) に実行名、実時間、CPU、再検証時間、呼出・使用設備・モデル・再試行・結果・台帳ハッシュを保存。故障は比較実験用の一時的な呼出置換。代替実装・検査器・出荷経路は実機能を使用。
* [初回実験ログ](production.log) の数値は版、条件、注文数、初回合格、検証済み、実時間ms、CPU ms、再検証ms、呼出、復旧、手直しの順。末尾は当初の代表14件監査。保管作業で残る24件を[反復台帳](repeats.zip) に収録し、[最終監査](audit.log) は全38件を読み直した。生産コードをインポートしない監査の範囲はファイル整合・保存製品・検査と許可など。元資料からの再検証は別途実施。
* [runs](runs) の a / b はE2 / E3。各条件1回目と計画交換の実物。例として[主設備のタイムアウト](runs/a-expense-timeout-1/summary.json)、[代替による復旧](runs/b-expense-timeout-1/events.jsonl)、[形状不良からの手直し](runs/b-maintenance-malformed-1/events.jsonl)、[計画交換](runs/b-maintenance-swap-1/g3.json)を参照。反復2・3回目はZIP内の同名IDで追える。
* [候補のCLI回帰](candidate.log) と別途提出した[保全](runs/maintenance)、[支出](runs/expense)、[未対応要求](runs/unsupported)、[開発票の一例](runs/ops-coverage)。maintenance と expense の表示用ファイルは納品ZIPを展開したもの。注文の summary.json と納品内の同名ファイルは別物。
* [E2切戻し](rollback.log) と[初号機・E1再生](historical.log)。個々の測定時間は環境依存。元添付と内部図面は配布対象外。

整理後の 4080bfb を空の環境から[再試験](reproduction.log)した。38件の終了結果、切替、製品一致、回帰、E2切戻しを再確認。研究報告の集計には初回測定だけを用いた。
