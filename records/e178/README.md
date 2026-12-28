# E178　研究用の試運転

[条件](../../docs/e178-protocol.md) ／ [調査](../../docs/e178-research.md) ／ [結果](../../docs/e178.md) ／ [隔離と計測](../../docs/measurement.md)

* [支援ありの修正](pilot.json) ／ [方法と実行結果](implementation.json) ／ [旧検査](independent.json)
* [既設](installed.json) ／ [別版](5.5.0.json)
* [既知注文の再制作](plot/) ／ [推論・式・現物](plot.json)
* [Python 3.12](python312.txt) ／ [3.14](python314.txt)

出荷処理を伴わない既知診断に限る。モデルの生成物を直接実行しない。Linux x86-64、Python 3.12.3、libseccomp、Z3 4.8.12。再推論なしに、全タグを保全したリポジトリで次を実行する。

```sh
python3 -B verify_modeling.py e178
```

別保管の e174/exam を含む親ディレクトリを末尾に与えると旧検査を再集計する。別版の確認には [PyPI](https://pypi.org/project/z3-solver/5.5.0.0/) の z3_solver-5.5.0.0-py3-none-manylinux_2_27_x86_64.whl の絶対パスを E178_Z3 に設定する。[照合する指紋](../../study_solver178.py)は固定。通常の設備を入れ替えない。

実機での新しい試行は新規の隔離作業域で E9_Q40 と E4_SERVER を設定し、cross_instruction178.py run と cross_representation178.py run にそれぞれ別の新規出力ディレクトリを与える。前者は修正対象・原因・実現方針を含む。後者に支援や事後評価は渡らない。再推論は別標本。切戻しは cpe-e177-v1 を別展開する。
