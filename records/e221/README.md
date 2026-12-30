# E221　既知課題での検査制作・検査の校正

[実験条件](../../docs/e221-protocol.md) ／ [結果・出典の訂正・採否](../../docs/e221.md)

* [model.json](model.json) は E220 の要求から、公開例を見ずに作った6本の検査、その応答と生成後の校正。モデルの製品欄は空のまま。既知の検査制作を正式納品に数えない。
* [sensitivity.json](sensitivity.json) は公開校正に使わなかった415入力での対照。[states.json](states.json) は手で置いた参照と不良仮説、状態探索と隔離した製品の観測。[expiry.json](expiry.json) は Z3 による有界診断、[shrink.json](shrink.json) は番号の置換関係を保つ反例の縮小。校正と製品の最終受入は別。
* 回帰試験 [Python 3.12](python312.txt) と [3.14](python314.txt) 各1,110件。初回の検査生成は 0e4efde。試験対象の生産実装は 1b6b686。後続の再生コマンドは記録不足時に再推論せず停止する。

タグを保持した Linux x86-64、Python 3.12、libseccomp、libz3.so.4（4.8.12.0）のクローンで、検査案と製品は既存の隔離設備だけで扱う。公開再生にはモデルも非公開検査も要らない。Z3の版や別解が異なる場合、記録との一致を再確認する。

```sh
python3 -B verify_modeling.py e221
git diff --exit-code 1b6b686 cpe-e221-v1 -- cpe tests bench_studio.py studio_evidence.py exam_studio.py docs/e221-protocol.md
```

全系列は `./verify_e221_series.sh`。再推論には E176 の E4_SERVER、E9_Q40、E176_14 と新規の保存先を使い、`python3 -B cross_reference221.py run "$NEW"`。切戻しは cpe-e220-v1 とその記録を別展開する。
