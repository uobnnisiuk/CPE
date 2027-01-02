# E291　実用文の再制作の調査

[条件](../../docs/e291-protocol.md) ／ [採否と推薦の利用](../../docs/e291.md) ／ [集計と原記録](comparison.json) ／ [推薦文の確認](recommendations.json)

[旧版の出荷記録](baseline/results.json)に[従来](baseline/prior.zip)と[E288](baseline/measures.zip)の2経路。[E290の運転](measures.zip)は[提出前停止](results.json)。生産実装は旧版 cpe-e288-v1 と新版 3e4aaf7e。受注一式と試験条件を 0b01367e で固定。全実物を封印後、同一依頼で匿名化した2案を独立2担当が審査。096ddc4d で閉鎖。受領後に推薦文を読み、選択した対象と本文のハッシュを照合。非公開資料は別保管。

公開再検証は版ごとに隔離した作業先で行う。各実装による運転と受入の再照合に続き、元資料の再生成、閉鎖後の計数と利用の再計算を行う。新規推論と独立票の再発行は行わない。生産コード・試験はE290から変更なし。[3.12](python312.txt)・[3.14](python314.txt) は同じ版の各1,314件の結果を再利用。切戻しは別作業先に cpe-e290-v1 を展開。調査の比較対照は cpe-e288-v1 を使用。

```sh
python3 -B verify_modeling.py e291
git diff --exit-code 0b01367e cpe-e291-v1 -- cpe tests examples/e291 docs/e291-protocol.md study_intake291.py
```
