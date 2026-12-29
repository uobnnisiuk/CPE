# E201　単位と受取精度の移転

[採否](../../docs/e201.md) ／ [固定条件](../../docs/e201-protocol.md) ／ [操作と限界](../../docs/e201-equipment.md) ／ [実測](equipment.json) ／ [別計算の残差](audit.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

Linux x86-64、Python 3.12、全タグを含むクローンで再生する。次の操作はCADを起動しない。

```sh
python3 -B inspect_transfer201.py check records/e201/equipment.json
python3 -B audit_transfer201.py records/e201/equipment.json | cmp - records/e201/audit.json
python3 -B verify_modeling.py e201
```

公開系列の再生は `./verify_e201_series.sh`。全回帰の環境はE194に同じ。実測は[既設設備の限定条件](../../docs/e201-equipment.md)を参照。製品や運用の許可を含まない。切戻しは cpe-e200-v1 と当時の台帳を別展開する。
