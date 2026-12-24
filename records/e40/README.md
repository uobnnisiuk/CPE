# E40　混合注文の実験記録

[比較条件](../../docs/e40-protocol.md) ／ [採否と限界](../../docs/e40.md) ／ [独立受入・比較](acceptance.json) ／ [3.12](py312.txt) ／ [3.14](py314.txt)

|実行方式|注文、待ち、予算、測定|検査済み製品|
|---|---|---|
|FIFO|[7件の記録](fifo/summary.json)|[4件](fifo/products)|
|2列|[7件の記録](lanes/summary.json)|[7件](lanes/products)|

[独立検査](../../audit_lanes.py)は `python3 -I -B audit_lanes.py` で再実行できる。各注文と製品を紐付け、表処理3種類の独立検査、生成物の公開例、承認済み製品の一致、時刻と消費量の整合を確認する。非公開部分の判定は記録の照合に限る。保管者は末尾に private/e9/held を付けて生成物の独立採点も行う。departures は `python3 -I -B audit_qualification.py private/e38/exam` を別に実行し、同じバイト列を照合した。採点用データ、認証情報、台帳は配布しない。

実機試験の再実行は専用Linux環境で、[運転手順](../../docs/e40.md)に従い E9_Q40 と E4_SERVER を設定し、保管者の検査データを分離して使う。検査データは生産・QAから読み出さず、全件の提供確定後に外部採点器が使用する。

```sh
python3 -I -B bench_lanes.py fifo private/e40/new-fifo
python3 -I -B bench_lanes.py lanes private/e40/new-lanes
python3 -B -m unittest discover -s tests
```

入力はスクリプトと各世代の注文に固定。完全な速度再現や確率的出力の同一性は求めない。全回帰試験には過去の実装も含み、単体試験での応答注入は実生産の件数に含めない。
