# E219　不合格の計算と利用側の接続

[事前条件](../../docs/e219-protocol.md) ／ [追加診断](../../docs/e219-follow.md) ／ [実測と採否](../../docs/e219.md)

* [標準4Bと14Bの6応答](owners.json)と[独立再採点](owners-score.json)。所有者の読み取りは説明だけの試行。空のモジュールを製品として数えない。
* [E218の4稿と過去243稿](reuse.json)、[変更別の独立再採点](reuse-score.json)。[工房での再生、過去稿、位置補完と適用範囲変更](connect.json)、[独立再採点と挿入による比較](connect-score.json)。封印した試行の出荷状態は変更しない。
* [Python 3.12](python312.txt) と [3.14](python314.txt) の試験各1,091件が成立。既知の課題に対する追加の別計算は公開再生の対象外。

タグを保持した Linux x86-64、Python 3.12、libseccomp のクローンで、保存した応答を使い、生成された処理は隔離設備だけで再生する。

```sh
python3 -B verify_modeling.py e219
git diff --exit-code 1e7fa22 cpe-e219-v1 -- cpe tests bench_studio.py studio_evidence.py exam_studio.py docs/e219-protocol.md cross_owner219.py
```

全系列は `./verify_e219_series.sh`。独立検査保有者は `python3 -B verify_modeling.py e219 "$EXAMS"`。再推論はE176で使用した E4_SERVER、E9_Q40、E176_14 を設定し、未使用の保存先で `python3 -B cross_owner219.py run "$NEW"`。切戻しは cpe-e218-v1 とその記録を別展開する。
