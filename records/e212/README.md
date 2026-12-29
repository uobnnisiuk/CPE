# E212　途中で既存の処理を組み合わせる

[実測と採否](../../docs/e212.md) ／ [事前条件](../../docs/e212-protocol.md) ／ [上位設備との比較](../../docs/e211.md)

* [運転](campaign.json)と[封印後の受入](results.json)。9つのZIPは各方式の現物と来歴。[途中稿と費用](capacity.json)、[各稿の成立](movement.json)、[追加照合](challenges.json)、[独立評価の較正](calibration.json)。受入は正式な最終稿に限る。
* [同じ途中稿の選択](joint.json)と[独立照合](joint-score.json)、[3案の適用範囲](../../docs/e212-scope.md)と[測定](scope.json)。
* [過去25注文の検討](../../docs/e212-coverage.md)で使った[公開仕様上の組合せ](limits.json)、[実物を使う案](coverage.json)、[固定後の独立照合](coverage-score.json)、[最初に変わる活動](prefix.json)、[変わった依頼への応答](branch.json)と[独立照合](branch-score.json)。既知の診断は出荷に含めない。
* [修正対象の切り分け](../../docs/e212-repair.md)、[6応答](repair.json)と[独立照合](repair-score.json)は受入終了後の診断。
* [Python 3.12](python312.txt) ／ [3.14](python314.txt) の回帰試験。

全タグを保持したクローンとLinux x86-64、Python 3.12、libseccompで記録を再生できる。生成プログラムの実行は隔離設備に限る。モデルの再起動は不要。

```sh
python3 -B verify_modeling.py e212
python3 -B study_limits212.py | cmp - records/e212/limits.json
python3 -B study_prefix212.py | cmp - records/e212/prefix.json
```

全公開系列は `./verify_e212_series.sh`。独立検査の保有者は過去の検査を含む親を指定して `python3 -B verify_modeling.py e212 "$EXAMS"`。新しい推論は別の空の運転先に、E176と同じ照合済みの E4_SERVER、E9_Q40、E176_14 を用いて `python3 -B bench_studio.py examples/e212 "$NEW"`。既知診断の再推論は各crossスクリプトのrunを別の空の運転先で実行する。過去の検査結果や診断の解釈を新規の生産へ渡さない。切戻しは cpe-e211-v1 と同版の記録を別展開。
