# E215　未使用の2注文と、既知の仕事の追試

[事前条件](../../docs/e215-protocol.md) ／ [実測と採否](../../docs/e215.md) ／ [出荷品71](products/basecomposea/q2/runs/dispatch/library.py.txt) ／ [出荷品83](products/basecomposeb/q2/runs/dispatch/library.py.txt)

* [封印記録](campaign.json)、各方式とseedのZIP、[受入](results.json)、[実物・比較・資源](capacity.json)、[独立成立の変化](movement.json)、[正負対照](calibration.json)、[改変検出](challenges.json)。5運転で風速報告1注文・2実装を出荷。
* [上位直接制作](direct.json)と[事後照合](direct-score.json)。[同じ途中稿と過去の全稿](transfer.json)、[修正順の変更](priority.json)と[事後照合](priority-score.json)、[上流修正後の全候補](unresolved.json)と[照合](unresolved-score.json)、[旧稿による予測](retract.json)と[先行事象を加えた結果](extend.json)、[電力の別の開始条件](restart.json)と[事後照合](restart-score.json)。[初稿の接続だけを変える比較](feed.json)と[事後照合](feed-score.json)も含め、いずれも出荷に加えない。
* [Python 3.12](python312.txt) と [3.14](python314.txt) は同じ固定したソースと試験、既設のオフライン環境で各1,079件。

全タグを保持したクローンで、Linux x86-64、Python 3.12、libseccompを用いる。公開再生にはモデル不要。生成プログラムを隔離外で実行しない。

```sh
python3 -B verify_modeling.py e215
python3 -B study_impact215.py records/e215 | cmp - records/e215/capacity.json
git diff --exit-code c030cbe cpe-e215-v1 -- cpe tests examples/e215 bench_studio.py studio_evidence.py exam_studio.py docs/e215-protocol.md study_impact215.py
```

全系列の再生は `./verify_e215_series.sh`。独立記録の保有者は `python3 -B verify_modeling.py e215 "$EXAMS"`。再推論はE176の既設設備で別の空の運転先を使用。原注文・公開例のみを渡す。4Bは `python3 -B bench_studio.py examples/e215 "$NEW"`、14B直接制作は `python3 -B cross_direct215.py run records/e215 "$DIRECT"`、過去の比較は cross_priority215.py と cross_restart215.py の run にそれぞれ空の出力先を渡す。採点は全応答固定後に限る。切戻しは cpe-e214-v1 と対応する記録を別展開。研究開始前は cpe-e213-v1。
