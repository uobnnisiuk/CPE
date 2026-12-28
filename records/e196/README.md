# E196　未使用ソフトウェアの実生産と追加診断

[事前条件](../../docs/e196-protocol.md) ／ [注文](../../examples/e196/manifest.json) ／ [測定・採否](../../docs/e196.md) ／ [試行と資源](capacity.json) ／ [独立検査の変化](movement.json) ／ [正式判定](results.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

[最初の未使用定義による拒否](terminal.json)は過去の記録を含む。後続の推論数は、除去後にそのまま完成できたと仮定した場合の最大削減機会。通常運転で実際に省けた回数は別に扱う。[実測欄を除いた対照](omitted.json)と[後続1稿だけの再照合](omit-check.json)も出荷には使わない。ZIPは封印した全試行。G3には不適合品や採用しなかった処理を含む。生成コードを直接実行しない。

Linux x86-64、Python 3.12、SQLite 3.45.1、libseccomp、Z3 4.8.12。対応する全タグを持つクローンで以下を実行。標準の公開再生に実推論・外部接続は不要。

```sh
python3 -B studio_evidence.py check examples/e196 records/e196
python3 -B study_fit196.py records/e196 | diff - records/e196/capacity.json
python3 -B cross_omit196.py check records/e196/omitted.json | diff - records/e196/omitted.json
python3 -B verify_modeling.py e196
```

過去分を含む公開再生は `./verify_e196_series.sh`。独立検査の非公開記録、e196の校正記録、e193の照合用記録を含む親を指定して `python3 -B verify_modeling.py e196 "$EXAMS"` で別途再生する。全回帰の環境は[E194](../e194/README.md)に同じ。

別標本の実運転は[手順](../../docs/studio.md)でe48をe196に替え、新しい隔離領域で行う。指紋照合済みの E9_Q40 と E4_SERVER を設定する。確定済みの記録からの再開は --resume。未確定の作業域は上書きしない。追加診断を新たに採取する場合は cross_omit196.py run に別の空の保存先を指定。切戻しは cpe-e195-v1 と対応する台帳を別展開。本番配備なし。
