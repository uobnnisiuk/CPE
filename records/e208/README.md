# E208　通常制作を維持した後の利用側の制作

[事前条件](../../docs/e208-protocol.md) ／ [寄与の確認](../../docs/e208-analysis.md) ／ [実測と採否](../../docs/e208.md) ／ [受入](results.json) ／ [全対比較](capacity.json) ／ [独立成立の変化](movement.json) ／ [改変検出](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

3注文×2方式×2 seed。正式出荷は座席案内1注文、4運転。[出荷物](products/)と封印記録（各方式のZIP）を分ける。生成物の直接実行は禁止。[上流を外す診断](probe.json)と[判定](probe-score.json)に対象なし。これは条件を満たす合成の未発動を示す。

* [過去40運転での接続と移植の比較](history.json)と[成立数](history-score.json)は既知の診断。実運転と混ぜない。[雨量の選択](dispute.json)は研究担当の支援による既知診断で、出荷しない。
* Linux x86-64、Python 3.12、libseccompと全タグのあるクローンで照合する。再生に追加推論は不要。

```sh
python3 -B verify_modeling.py e208
python3 -B study_bridge208.py report records/e208 | cmp - records/e208/capacity.json
python3 -B cross_dispute208.py check records/e208/dispute.json | cmp - records/e208/dispute.json
```

全公開系列は `./verify_e208_series.sh`。権限のある担当は対象の過去版を含む独立記録の親で `python3 -B verify_modeling.py e208 "$EXAMS"` を実行する。別の実運転は[既存手順](../../docs/studio.md)のe48をe208に読み替える。切戻しは cpe-e207-v1 と元の台帳を別展開。全回帰の環境はE194と共通。標準設備・本番の変更なし。
