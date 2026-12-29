# E211　既知の途中稿と設備の比較

[実測と採否](../../docs/e211.md) ／ [事前条件と追加対照](../../docs/e211-protocol.md) ／ [雨量の観測](../../docs/e211-witness.md) ／ [先行研究](../../docs/e211-research.md)

* [初稿・局所制作・現物の提示](capacity.json)と[独立照合](capacity-score.json)。4Bの既存の初稿と局所制作はE209・210の封印済み記録を利用した。
* [局所と同じseedの直接制作](slot.json)と[独立照合](slot-score.json)。[元の処理を保持した再構成](chain.json)と[独立照合](chain-score.json)。
* [観測を得るための有限探索](witness.json)は公開入力と両案の実行から構成した。既存の判断は依頼全体が一致した場合だけ参照する。
* 回帰試験 [Python 3.12](python312.txt) ／ [3.14](python314.txt)。本番への接続や新たな出荷はない。

全タグを保持したクローンとLinux x86-64、Python 3.12、libseccompで、生成プログラムは直接実行しない。記録の再検証にはモデル不要。

```sh
python3 -B verify_modeling.py e211
python3 -B cross_capacity211.py check records/e211/capacity.json | cmp - records/e211/capacity.json
python3 -B study_witness211.py | cmp - records/e211/witness.json
```

全公開系列は ./verify_e211_series.sh 。独立記録を保有する担当は、過去の記録の親を指定して `python3 -B verify_modeling.py e211 "$EXAMS"`。再推論はE176と同じ照合済みのE9_Q40、E176_14、E4_SERVERを設定し、各crossスクリプトのrunへ異なる空ディレクトリを指定する。既に保存した応答は再生照合してから続行する。事後の判定を新規の選定には使わない。切戻しは cpe-e210-v1 と同版の台帳を別展開。
