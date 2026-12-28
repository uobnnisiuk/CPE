# E188　既知7試行の再構成

[事前条件](../../docs/e188-protocol.md) ／ [実測と採否](../../docs/e188.md) ／ [推論・設備・判定の不一致](trial.json) ／ [独立照合](trial-check.json) ／ [接続と部分除去](composition.json) ／ [Python 3.12](python312.txt) ／ [3.14](python314.txt)

元の注文と確認関数はE186・187の記録。正式出荷・本番変更なし。Linux x86-64 の従来環境で cpe-e188-v1 を別展開し、生成コードを直接実行せず隔離再生する。

```sh
python3 -B cross_contract188.py check records/e188/trial.json | cmp - records/e188/trial.json
```

全タグがあれば ./verify_e188_series.sh 。非公開照合は別保管の e186/exam、e187/exam を含む親を指定し python3 -B verify_modeling.py e188 "$EXAMS" 。新規の実推論は[運転手順](../../docs/studio.md)の設備を指定し cross_contract188.py run に新規出力先を渡す。再推論は別標本。切戻しは cpe-e187-v1 とその台帳を別展開する。
