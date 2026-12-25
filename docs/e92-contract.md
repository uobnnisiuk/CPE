# E92　執筆資料を操業時QAで読めるか受注時に確かめる

[E90の記録](e90.md)では、本文の £ を GBP に替えた試験でも、引用した資料に £ が残り操業時QAが判定不能になった。[事後検査](../exam_studio.py)は同じ資料を読めるため、事後検査だけではこの障害を発見できない。

[受注処理](../cpe/studio/instruments.py)は `writing` の全添付資料を[操業時QA](../cpe/studio/inspection.py)の文字規則で点検する。印字可能なASCII、改行（LF）、`‘’“”–—…` が対象。依頼文にはこの制限を追加しない。資料が一つでも読めなければ、作業領域の作成・推論の前に `Blocked` で止め、理由を `infrastructure: writing source unavailable to technical QA` とする。資料の変換や除外は行わない。

どの資料が判断を左右するかは受注時には分からない。引用せずに済む資料が原因で止まる場合もある。停止は設備上の制約として記録し、製品の欠陥を推定しない。通過しても本文の表記・数値・引用・意味の検査は残る。評価前の[三経路の校正](../calibrate_e91.py)も引き続き必要になる。

[回帰試験](../tests/test_e92_contract.py)は合成例と[E90の原注文](../examples/e90/writing.json)を使う。過去の判定と集計は維持し、[公開証跡](../records/e90/README.md)は当時のタグ `cpe-e90-v1` で再検証する。
