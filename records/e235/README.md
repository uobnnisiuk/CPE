# E235　既知の利用先と適用時期

[条件](../../docs/e235-protocol.md) ／ [結果と採否](../../docs/e235.md)

* [既知80運転](known.json)と[変更した稿の独立集計](known-score.json)。発注・依頼先・開始・本文と公開側の採否を比較。matched は実推論との照合、omitted は早く終了して省いた分。opportunities は試す前の判断、proposals は実際に再検査した別版。製品本文のダイジェストとG3の version は別。元の実行契約不適合は未測定。
* [供給元の除外・改名・競合](ablation.json)と[別集計](ablation-score.json)。[待機に用いた観測と受取側の上限](window.json)と[4案の独立比較](window-score.json)。[公開G1での別担当の事後診断](domain.json)では分の範囲を両端込みで記載。独立受入の条件を生成し直す処理ではない。
* [照合のCPU時間](cost.json)は任意で python3 -B study_cost235.py により再計測できる。環境依存で時間の一致は求めない。[3.12.3](python312.txt)と[3.14.11](python314.txt)の回帰。全検算には既設の隔離設備と全タグを使用。

```sh
python3 -B verify_modeling.py e235
git diff --exit-code 681bc96 cpe-e235-v1 -- docs/e235-protocol.md
git diff --exit-code 6c229a8 cpe-e235-v1 -- cpe tests
git diff --exit-code e530ba3 cpe-e235-v1 -- study_context235.py records/e235/known.json
git diff --exit-code 89b285c cpe-e235-v1 -- study_ablation235.py records/e235/ablation.json
git diff --exit-code 24ba5fb cpe-e235-v1 -- study_window235.py records/e235/window.json
```

非公開資料の保有環境では `python3 -B verify_modeling.py e235 "$EXAMS"` で各公開判断も再生成して固定後の比較を照合。系列は `./verify_e235_series.sh`。切戻しは cpe-e234-v1 を当時の記録と別展開する。
