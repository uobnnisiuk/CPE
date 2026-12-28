# E185　既知4試行の再構成

[事前条件](../../docs/e185-protocol.md) ／ [実測と採否](../../docs/e185.md) ／ [推論・設備・製品形式の案](trial.json) ／ [独立照合](trial-check.json) ／ [Python 3.12](python312.txt) ／ [3.14](python314.txt)

元の注文と確認関数はE184の記録。正式出荷・本番変更なし。Linux x86-64 の従来環境で cpe-e185-v1 を別展開し、生成コードを直接実行せず隔離再生する。

```sh
python3 -B cross_forward185.py check records/e185/trial.json | cmp - records/e185/trial.json
```

全タグがあれば ./verify_e185_series.sh 。非公開照合は別保管の e184/exam を含む親を指定し python3 -B verify_modeling.py e185 "$EXAMS" 。新規の実推論は[運転手順](../../docs/studio.md)の設備を指定し cross_forward185.py run に新規出力先を渡す。再推論は別標本。切戻しは cpe-e184-v1 とその台帳を別展開する。
