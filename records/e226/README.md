# E226　運転と再生

[事前固定](../../docs/e226-protocol.md) ／ [切替の追加条件](../../docs/e226-follow.md) ／ [事後の比較条件](../../docs/e226-comparison.md) ／ [分析・費用・採否](../../docs/e226.md)

* [公開注文](../../examples/e226/q1.json)、[校正結果](calibration.json)、[運転順](campaign.json)、[封印後の判定と記録の照合値](results.json)。各方式のZIPに開始条件、G3、推論・設備履歴と停止記録がある。出荷物なし。a は71、b は83。
* [活動と負担](capacity.json)、[版ごとの独立成績の増減](movement.json)、[同じ推論枠の比較](displacement.json)。[部品](parts.json)と[独立成績](parts-score.json)、[改変検出](challenges.json)も全運転が対象。
* [同じ応答を使った切替](switch.json)と[独立集計](switch-score.json)。[観測を外した対照](withdraw.json)と[独立集計](withdraw-score.json)。保存時の辞書のキー順で組み立てると実物と異なり照合で停止したため、採点後の再生側で元の構文解析の行位置から順序を復元し、実物との完全一致を確認した。生産側や元の記録に変更はない。
* [得失を加えた追加推論](comparison.json)と[独立集計](comparison-score.json)。実運転後の別比較。公表記録から再現するときはモデルを起動しない。
* [Python 3.12](python312.txt)・[3.14](python314.txt) 各1,129件。E225と同じ生産・試験ソース cf42317 の結果を共用。注文と運転条件は99e4a67で固定。追加分析は各版のタグで照合する。

全タグを持つLinux x86-64、Python 3.12、libseccomp環境で実行する。

```sh
python3 -B verify_modeling.py e226
git diff --exit-code 99e4a67 cpe-e226-v1 -- cpe tests examples/e226 bench_studio.py studio_evidence.py exam_studio.py docs/e226-protocol.md
git diff --exit-code cpe-e225-v1 cpe-e226-v1 -- cpe tests
```

非公開検査を保有する場合は `python3 -B verify_modeling.py e226 "$EXAMS"`。全系列の入口は `./verify_e226_series.sh`。新規の実運転は E4_SERVER と E9_Q40 を用意し、未使用の出力先で `python3 -B bench_studio.py examples/e226 "$NEW"`。追加診断の再取得は別の新規出力先を指定して `python3 -B cross_comparison226.py run "$DIAGNOSTIC"`。切戻しは cpe-e225-v1、変更前の基準は cpe-e224-v1 をそれぞれ当時の記録と別展開する。
