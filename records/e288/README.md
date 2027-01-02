# E288　測定した表の事実と、4Bの判断を組み合わせる

[事前条件](../../docs/e288-protocol.md) ／ [上位評価と採否](../../docs/e288.md) ／ [全応答](measures.zip) ／ [先行一致・利用先](comparison.json) ／ [受入判定](results.json)

4680851e で実装、G1と実験を固定。既知の1件を新規に運転。封印後、匿名の独立2担当が判断し、72788f66 で受入と許可を閉鎖した。納品した[推薦文](products/measures/q1/runs/dispatch/report.txt)・[表](products/measures/q1/runs/dispatch/table.csv)は受領時のまま。非公開の受入条件と審査理由は含めない。受領物のハッシュ、選択した行、[実施した測定](profile.json)の対応を再検証できる。

```sh
python3 -B verify_modeling.py e288
git diff --exit-code 4680851e cpe-e288-v1 -- cpe tests examples/e288 docs/e288-protocol.md
```

[Python 3.12](python312.txt) と [3.14](python314.txt) の各1,312件は通常の全回帰。別途、独立受入・出荷検証後に診断を実施した。診断の再現は試験環境で、4680851e の展開先を作業ディレクトリとし、別に展開した cpe-e288-v1 を環境変数 RELEASE に指定する。3.12の既設回帰環境、空のホーム、オフライン設定を使用する。release と異なる場所に書き出す。時間の一致は前提にしない。出荷・制御の権限は無い。

```sh
python3.12 -B - "$RELEASE/records/e288/comparison.json" "$HOME/profile.json" < "$RELEASE/study_profile288.py"
```

切戻しは別作業先で cpe-e287-v1。通常経路の設定変更なし。
