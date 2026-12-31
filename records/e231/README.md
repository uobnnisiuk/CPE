# E231　公開の実測と独立した評価

[診断条件](../../docs/e231-protocol.md) ／ [実測と採否](../../docs/e231.md)

* [E230から分けた稿と8提案](focus.json)。全体契約の再検査後に比較。元の各版は E230 の記録にある。
* [公開観測](visibility.json)を e44a9c8 で固定し、[独立照合](visibility-score.json)を追加。veto は当初の損失と混在を合わせた調査案。後の実装の追加見送りは protect に限定。公開同点でも比較対象外の回数は totals に含める。
* [部分列の選び方](../../docs/e231-difference.md)と[結果](difference.json)、[前後で保存される要件の選定](../../docs/e231-prefix.md)、[入力と必要な出力](prefix.json)、[実測](prefix-check.json)。後者は a515738 に期待を固定した既知診断。tests と checks を運転名と入力順で対応させる。
* [照合済みの納品本文](preserve.json)と[既知の変更機会](retention.json)。後者は 7b3f4a5 で固定。matched は当時の応答を同じ依頼で使えた回数。next_request があればそれ以降は未測定。tools は中断時はそこまでの実績。最後まで再生した運転の[独立集計](retention-score.json)だけを収録。passed が null なら実行未成立。
* 生産側・回帰試験の固定 dc332c5。[Python 3.12](python312.txt) ／ [3.14](python314.txt)。個別の公開再生は全タグを持つ Linux x86-64、Python 3.12、libseccomp で実行。

```sh
python3 -B verify_modeling.py e231
git diff --exit-code dc332c5 cpe-e231-v1 -- cpe tests
git diff --exit-code e44a9c8 cpe-e231-v1 -- records/e231/visibility.json
git diff --exit-code a515738 cpe-e231-v1 -- records/e231/prefix.json
git diff --exit-code 7b3f4a5 cpe-e231-v1 -- records/e231/retention.json
```

独立検査を保持する環境では `python3 -B verify_modeling.py e231 "$EXAMS"` で非公開範囲も照合する。全系列は `./verify_e231_series.sh`、切戻しは cpe-e230-v1 と当時の受入資料を別展開。既知の判断根拠や検査内訳を以降の発注に供給しない。
