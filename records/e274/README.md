# E274　観測時点の予約と継続の監査

[実測](../../docs/e274.md) ／ [計画](../../docs/e274-protocol.md) ／ [過去32開始](paths.json)

* 基準 cpe-e273-v1。比較運転 b846f6dd、[既知注文](../../examples/e274/manifest.json)と比較先 6aa26582、集計 ce755507、交差比較 469619ef。E251の既知注文を開始83で再度制作した。運転中は両経路とも通常の Review まで。新規出荷には数えない。
* [予約と復元の照合](comparison.json) ／ [主運転](baseretuneb.zip) ／ [同じ先行成果からの継続](forks/q2/baseanchorb.zip) ／ [費用と活動](cost.json) ／ [交差別版の公開成績](peer.json)を 9fabe855 で固定した。[両経路の独立採点](cost-score.json) ／ [交差の独立採点](peer-score.json)はE251の基準を照合してから実施。null は未測定。
* primary.prefix は共通分。各 tail は以後の実測。alternative.cold は別の隔離先での先行再構成。total は各経路の単独相当、actual は重複を除いた両経路の実費。elapsed_ns は比較手順全体。途中の cpu_ns は稼働中の子を含まず、終了後の process_cpu_ns だけが総費用に使える。
* [Python 3.12](python312.txt) ／ [3.14](python314.txt)。切戻しは別作業先で cpe-e273-v1。次の再検証はモデルを呼び出さない。

```sh
python3 -B verify_modeling.py e274
git diff --exit-code 6aa26582 cpe-e274-v1 -- cpe tests study_fork274.py examples/e274
```
