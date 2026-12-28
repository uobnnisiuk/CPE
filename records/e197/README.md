# E197　既設KiCadと単位の受渡し

[事前条件](../../docs/e197-protocol.md) ／ [設備の操作](../../docs/e197-equipment.md) ／ [判断と採否](../../docs/e197.md) ／ [実測](equipment.json) ／ [選択](choices.json) ／ [利用結果](handoff.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

Linux x86-64、Python 3.12、SQLite 3.45.1のFTS5。タグの保存値から次の手順で再生できる。実推論、CAD、ネットワークを使用しない。

```sh
python3 -B inspect_export197.py check records/e197/equipment.json
python3 -B cross_handoff197.py check records/e197/equipment.json records/e197/choices.json | diff - records/e197/handoff.json
python3 -B verify_modeling.py e197
```

全タグの公開再生は `./verify_e197_series.sh`。全回帰の環境は[E194](../e194/README.md)に同じ。実際の再測定は同じ承認範囲・隔離環境の下、指紋一致する既設版でのみ inspect_export197.py observe を使う。別の推論標本は標準設備の E9_Q40 と E4_SERVER を設定し cross_handoff197.py run に記録済みの設備ファイルと新しい保存先を渡す。切戻しは cpe-e196-v1 と対応する台帳を別展開。製品の注文、製造、常用認定なし。

[事後の設定照合](resolution.json)は上記の verify_modeling.py に含む。個別の再生は `python3 -B study_default197.py records/e197/equipment.json | diff - records/e197/resolution.json`。実測した3操作を再利用し、CADや4Bを再起動しない。
