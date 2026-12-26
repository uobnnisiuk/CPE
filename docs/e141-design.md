# E141以降　裁定に必要な観測を作る

[E140までの判定](e140.md) ／ [責務](e31-architecture.md) ／ [恒常指針](standing-research.md)

[差分検査とテストオラクルの調査](https://philmcminn.com/publications/barr2015.pdf) の論点を、設計の異なる解釈にも適用する。[能動的な問い合わせ](https://homepages.math.uic.edu/~lreyzin/papers/angluin88.pdf) では例の所属を信頼できる相手に問える設定がある。ここでは生産中にその相手はいない。[実験目的を先に定める考え方](https://itl.nist.gov/div898/handbook/pri/section3/pri31.htm) を使い、今ある案と再構成案で何が破れるかを原資料の操作に戻って調べる。原資料を異なる表現へ移す作業も同一の軽量モデルが担うので、二重の誤読は残る。

[Z3](https://theory.stanford.edu/~nikolaj/programmingz3.html) に制約解と現物代入、既設の隔離 Python に具体的な適用を委ねる。G1 と出力欄は不変。L3 は G2 上で直接終了、観測、関係の再構成、別表現での計算を必要時に選び、L2 は既存上限と検査余力を監督する。L1 が候補を伏せた別文脈で実験を作る。XRI を通じ L0 で実行し、G3 に原文の版、関数、実引数、個々の返値、判断、提案と採用を残す。候補間の違いを説明する言葉を採点根拠にしない。独立 QA と GOV の受入・出荷は変更しない。IMP では比較後に対象範囲を決める。研究文献や非公開条件は生産側に渡さない。
