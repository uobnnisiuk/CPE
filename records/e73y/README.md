# E73　未使用保守の異常停止記録

[条件](../../docs/e73-protocol.md) ／ [注文](../../examples/e73y/task.json) ／ [非公開基準の指紋](../../examples/e73y/criteria.json) ／ [原因と判断](../../docs/e73.md)

**両群とも台帳再生で停止。出荷禁止。** [未確定記録](unreleased.zip)は検査用データで、内部の生成コードを直接実行しない。通常の受入済み記録と異なり、キャンペーン完了・提供許可・成果物はない。[停止情報](closure.json) ／ [資源](accounting.json) ／ [反復検査](diagnosis.json)。

cpe-e73-v1 の隔離環境で実行。

```sh
python3 -B quarantine_e73.py | diff - records/e73y/accounting.json
python3 -B repeat_e73.py
```

上段は未確定台帳の内容と集計の整合を確認する。下段は既存ワーカーを使い各版を8回ずつ再検査する。非公開判定4回も行う場合は末尾に基準の保存先ディレクトリを渡す。異なるプロセスで結果が変動するため判定分布のバイト一致を求めない。確認用の再実行から良い版を拾い上げたり出荷したりしない。
