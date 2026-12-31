# E227　既知注文からの分岐と検算

[比較条件](../../docs/e227-protocol.md) ／ [差分適用](../../docs/e227-transfer.md) ／ [継続条件](../../docs/e227-continuation.md) ／ [分析と採否](../../docs/e227.md)

* [E224の再生とE226の単一枠比較](known.json)・[独立集計](known-score.json)。操業と同じ設備・生成条件で、既存応答がない4依頼を08130acで追加取得。発注メッセージ、生成記録、組立と対象を再検算できる。[実際に届いた情報と変更](use.json)はコード一致を証拠の利用の証明にしない。
* [既存の差分適用](transfer.json)・[独立集計](transfer-score.json)。元のプログラムを既定の設備で改めて組み立てる。extra は後続推論の機会を保持したまま使える余剰を超える試行。
* [過去の全対象](opportunity.json)は従来の公開検査結果を使った最初の発注差までの確認。[納品本文の照合](preservation.json)は実際に同じ応答を使い、公開試験・技術検査を繰り返した記録。対象指定を変えた後の応答を元の稿から推定しない。
* [補完で最初の依頼差が生じる全経路](continuation.json)・[独立集計](continuation-score.json)。from_receipt は同じ要求、設備、メッセージ、seed、生成上限で取得済みの応答を照合した値。null は新たな推論。開始時点から全枠を計上したトークンと、再生を含む計算時間は異なる。新規出荷は行わない。
* 生産と回帰の版は6fe5e56。[Python 3.12.3](python312.txt)・[3.14.11](python314.txt) で各1,137件。分析スクリプトはタグで再生する。

Linux x86-64、Python 3.12、libseccomp、全タグのある環境で実行する。公開検算にはモデルの再起動は不要。

```sh
python3 -B verify_modeling.py e227
git diff --exit-code 08130ac cpe-e227-v1 -- cpe cross_subject227.py
git diff --exit-code 6fe5e56 cpe-e227-v1 -- cpe tests
git diff --exit-code 24b9733 cpe-e227-v1 -- cross_continue227.py
```

独立検査保有者は `python3 -B verify_modeling.py e227 "$EXAMS"` でE196・E208・E226を再照合する。全系列は `./verify_e227_series.sh`。新規診断は環境変数 E4_SERVER・E9_Q40 に既設設備を指定し、`python3 -B cross_subject227.py run "$NEW"` と `python3 -B cross_continue227.py run "$OTHER"` に異なる新規出力先を渡す。後者は当時の単一枠比較の応答を使う。切戻しは cpe-e226-v1 を元の記録と別展開する。
