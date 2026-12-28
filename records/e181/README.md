# E181　保存済みの候補に対する既知診断

[事前条件と追加の切り分け](../../docs/e181-protocol.md) ／ [結果](../../docs/e181.md) ／ [隔離と計測](../../docs/measurement.md)

* [条件名と真偽値](cases.json) ／ [独立照合](cases-check.json)
* [単一の真偽値](compact.json) ／ [独立照合](compact-check.json)
* [範囲を拡げた実行](domain.json) ／ [独立照合](domain-check.json)
* [Python 3.12](python312.txt) ／ [3.14](python314.txt)

既知診断で出荷なし。生成された関数は未信頼であり、直接実行しない。Linux x86-64、Python 3.12.3、libseccomp、Z3 4.8.12。全タグを保ったリポジトリで次を実行すると、モデルを再起動せずに運転と範囲診断を再生できる。

```sh
python3 -B verify_modeling.py e181
```

別保管の e179/exam と e180/exam を含む親を末尾に指定すれば、合否と誤判定の集計も再検証する。実機での再推論は別標本。E9_Q40 と E4_SERVER を設定し、隔離した別展開で cross_candidates181.py run に新規の出力ディレクトリを指定する。単一真偽値の試行では別の出力先を用い、末尾に --compact を付ける。切戻しは cpe-e180-v1 とその台帳を別展開する。
