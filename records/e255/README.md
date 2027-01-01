# E255　受渡しと共同制作の比較

[事前条件](../../docs/e255-protocol.md) ／ [結果・採否](../../docs/e255.md) ／ [発注順](../../examples/e255/manifest.json)

* bb7087aで生産コードと試験、f9620d8で注文と比較条件、b783c53で測定コードを固定。区分Aの標準4B。aは開始71、bは開始83。発注と検証は別担当。制御担当が注文内容と成果を開いたのは実運転の全20件終了後。
* 9133082で[校正](calibration.json)、[運転](campaign.json)、[正式受入](results.json)、[費用と各版](production.json)、[成立条件の得失](movement.json)、[独立照合](production-score.json)、[観測と制御](decisions.json)、[単独担当](duties.json)と[その照合](duties-score.json)、[改変拒否と復旧](challenges.json)を固定。各ZIPにはG1、全発注、観測、採否、来歴。単独担当を別に発注した運転はない。非公開検査と補足照合の実装は別途保管。
* しりとりの正式納品は[対発注](products/basepairworka/q2/runs/dispatch/library.py.txt)と[受取変更可](products/basereceivera/q2/runs/dispatch/library.py.txt)の2運転、同一の1本文。SHA-256 は d261424c848e308d74be546027accbd5f0d20bf3bde903314dbd7728ff6915da。どちらも受取変更なし。
* [Python 3.12](python312.txt) ／ [Python 3.14](python314.txt)。生産コードと試験の差分がないE254から共用。全件の独立QAの再照合は隔離保管側で実行する。公開の再現は次のとおり。切戻しには別の作業先で cpe-e254-v1 を展開する。研究用の受取変更を含まない版は cpe-e253-v1。

```sh
python3 -B verify_modeling.py e255
git diff --exit-code f9620d8 cpe-e255-v1 -- cpe tests examples/e255 bench_studio.py studio_evidence.py exam_studio.py
```

[第3枠の追加診断](../../docs/e255-contrast.md)は e8315de で固定。5dc419e で [6件の発注・応答・計測](contrast.json)を固定後、[独立再照合](contrast-score.json)した。null は未観測。追加診断での出荷なし。
