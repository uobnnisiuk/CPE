# E192　電子機器の生産準備で何を調達するか

**最初の判断は、汎用モジュールで必要な機能を確かめる段階と、専用基板の設計を始める段階を分けること。** 前者ではメーカーの技術資料、開発環境、対象機能の公開仕様、独立に結果を観測するホスト側の設備を優先する。下の4件はいずれも調査候補のまま。2026年12月29日（日本時間）に各リポジトリの既定ブランチの版を固定して資料を読んだ。外部コードの実行、依存先の取得・導入、実機接続、製造、購入、権限変更は行っていない。

## 手元の能力と不足

[E31の情報契約](e31-architecture.md)を用い、合意した動作と利用環境をG1、段取りと設備をG2、対象版・観測とその適用範囲をG3に分けられる。[既存の隔離実行](../cpe/studio/lab_worker.py)は小さな計算や状態遷移の比較に使える。ハードウェア、ドライバ、クロスコンパイラの同等性は保証しない。E191のCPEで基板検査、書込み、実機測定を担う承認済みのXRI操作は確認できなかった。

現環境では既設の KiCad CLI 7.0.11 の版・ヘルプを照合した。`sch` と `pcb` の下位操作はともに `export` だけ。ネットリスト、Gerber、穴、部品位置、STEPなどは出力候補になる。[7.0のCLI仕様](https://docs.kicad.org/7.0/en/cli/cli.html)とも一致する。ここで確認したのは操作名まで。[9.0のCLI](https://docs.kicad.org/9.0/en/cli/cli.html)にある `sch erc` と `pcb drc` を期待して現版を呼ぶと工程が成立しない。GUIでの可否は今回の測定外。既設版を置換せず、専用基板が必要になった時点で別環境での検証費用と比較する。

## 4件を使うとすれば

|候補と確認版|調達できる機能と制限|前提、権利と採否|
|---|---|---|
|[OpenPE](https://github.com/Open-Power-Electronics/OpenPE/tree/2fe833d674cfb8b5b124175a09cace5b3d3a919d)　[本体 0.3.1](https://github.com/Open-Power-Electronics/OpenPE/blob/2fe833d674cfb8b5b124175a09cace5b3d3a919d/package.json)|電源回路・配線・組立を扱うデスクトップ環境。KiCad 10形式を扱い、単体で設計規則検査や製造データ出力も掲げる。電磁適合性の認証を代替しない。既設の7との往復は未確認。|Windows x64、macOS arm64、Linux x64。ngspice等を同梱し、組立・STEPプレビューにWebGPUが必要。ソースからはNode.js・Rust/Wasm等。Apache-2.0と[第三者表記](https://github.com/Open-Power-Electronics/OpenPE/blob/2fe833d674cfb8b5b124175a09cace5b3d3a919d/NOTICE)、作例固有の条件を分ける。電源解析の実需まで保留。外部エージェントへの資料送信は行わない。|
|[usb-rea](https://github.com/emirmrkaljevic/usb-rea/tree/0e400dc385895b7d77b4feb83b46f2a5e10e97b1)　[0.7.30](https://github.com/emirmrkaljevic/usb-rea/blob/0e400dc385895b7d77b4feb83b46f2a5e10e97b1/pyproject.toml)|既存のUSB記録から操作と通信の対応を推定する。READMEはalpha、記載版は0.7.28で配布設定と差がある。既知仕様の正否を独立に判定できる根拠はない。|[MIT](https://github.com/emirmrkaljevic/usb-rea/blob/0e400dc385895b7d77b4feb83b46f2a5e10e97b1/LICENSE)。Python 3.10以上、PyUSB、MCPが依存先。仕様のある機器は公式の相互運用試験を優先し、今回は採用しない。記録の外部共有・生成ドライバの実行は対象外。|
|[kicad-pcb-workflow](https://github.com/hminhphi/kicad-pcb-workflow/tree/7d457ccd2f8246f9cb9e9ef71db79e9de0bae45d)　公開リリース未確認|回路・基板・製造データをつなぐ手順とスクリプト。作者の試験はWindows 11とKiCad 10.0.8。実例の電流分布は計算結果。|[MIT](https://github.com/hminhphi/kicad-pcb-workflow/blob/7d457ccd2f8246f9cb9e9ef71db79e9de0bae45d/LICENSE)。KiCad MCPサーバー最低版はKiCad 9、ほかにpcbnew、Node.js 18以上、検査用のPyMuPDF・NumPy等。既設版が条件外。追加の配線ツールや依存物の自動取得、エージェント設定の変更を許可しない。|
|[electronic-parts-3d](https://github.com/sin1n24/electronic-parts-3d/tree/0fee7c164ecd31a71e9be9abd49c2e4e4d85cea1)　資料版1.14.0|239種のSTEP/STLと64種のM5Stack由来のSTL/3MF。寸法根拠には等級があり、実物との照合は未実施。候補部品が決まった後の筐体干渉の予備確認に限る。|対応するCADと単位・原点・姿勢の照合が必要。[基本はCC BY 4.0、M5Stack分とそのカタログ派生物はMIT](https://github.com/sin1n24/electronic-parts-3d/blob/0fee7c164ecd31a71e9be9abd49c2e4e4d85cea1/LICENSE)。実部品の図面と公差、現物を優先する。外形モデルからランドや端子番号を確定しない。|

## 検証と再利用の単位

1. **モジュール**　対象版、電源、端子、開発環境、依存物の版と許可を固定。隔離ビルド、接続時の識別、操作による応答、切断・再接続を段階別に記録する。未実行は未確認とする。
2. **専用基板**　寸法や消費電力の要求が確認できたら、回路図・部品表とネットリスト、基板・規則設定と検査結果、製造データと再読取結果を版で対応付ける。既知の不良を含む試験用図面でも検出を確かめる。製造可否と発注許可は別に判断する。
3. **現物**　組立版、電気的な安全、機能、使用環境ごとの適合を独立に評価する。配線の規則検査だけで電源や動作の安全を判定しない。
4. **次の機器**　IMPには版と対応操作の確認手順、再現ビルド、検査用対照、結果の読取手順などを候補として残す。別注文の納品品質・時間・再準備費を測ってから再利用を評価する。版、部品型番、ルール、ツールの権限が変われば、影響する検査の根拠を更新する。導入と撤回はGOVで行う。

本調査で実施したのは現行設備との照合と調達判断まで。基板設計、検査の実行、実装、実機動作、安全性、別機器への転移はすべて未確認。

追補　[E197](e197.md)では配置用CSVの生成と単位の受渡しを固定入力で試験した。操作一覧の確認から進んだ範囲と、製品での未検証部分は[設備記録](e197-equipment.md)を参照。
