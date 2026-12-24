# E48　実生産・検証記録

[比較条件](../../docs/e48-protocol.md) ／ [研究報告](../../docs/e48.md) ／ [運転・監査手順](../../docs/studio.md)

|記録|内容|
|---|---|
|[通常](agent.zip)・[別案照合](reconcile.zip)|封印したG1・G2・G3、工程要求・応答、途中の全候補、技術判定、設備・時間票|
|[独立検査](results.json)|初稿と最終案の判定、提供有無、試験・評価原票の指紋。提供は products 以下のみ|
|[対応比較](matches.json)・[方式別](paired.json)|分岐前の実行と中間稿の一致、追加推論数、修正、拒否、所要資源|
|[全試験の追跡](traces.json)|E45からの領域、推論順、道具の使用、指示、内容差、独立合格の対応|
|[異常試験](challenges.json)・[過去版](past-challenges.txt)|隔離コピーで改変を試したときの停止理由。通常試験とは別枠|
|[3.12](python312.txt)・[3.14](python314.txt)|回帰試験と依存の確認|

```sh
python3 -B studio_evidence.py check examples/e48 records/e48
python3 -B study_studio.py records/e48 | diff - records/e48/paired.json
python3 -B match_studio.py records/e48 | diff - records/e48/matches.json
python3 -B trace_studio.py | diff - records/e48/traces.json
python3 -B challenge_studio.py | diff - records/e48/challenges.json
```

各版の check は当時のタグを展開した環境で実行する。過去版の異常試験ではE48の challenge_studio.exercise にE46・47それぞれの版のモジュールと入力・記録の組を与えた。E45の採点一覧欠落は旧版で「報告との不一致」により停止。E46から要求一覧自体との照合を加えた。

changes は KEEP 以外の再提出回数で、同じ内容の再提出も含む。traces の changed は初稿と最終稿の内容差、matches の changed は分岐前と分岐後の差。技術検査のあと独立受入まで進めなかったものを不合格に含める。ツールの消費はXRI要求で、元実装と候補の実行を比較する1要求が2回の隔離実行を伴うことがある。生産の時間は起動・ツール・検査・履歴の照合を含む。grade_ns は判定計算と該当する出荷処理の時間。評価原票の作成、独立審査の時間と消費、全件再生や回帰試験の時間は生産速度に含めていない。

Python 3.12.3 と 3.14.11 で各453件合格、依存整合。既存のE1〜E44のテストを含む。過去の全モデル運転を再生成したという意味ではない。今回の6運転は独立受入0件で、正式な products はない。出荷許可を入れ替える追加試験は、出荷ありのE46・47で実施した。
