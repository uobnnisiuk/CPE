# E13　表記と出荷の照合

[報告書](../../docs/e13.md) ／ [原注文](../../examples/e10/final/depot.json) ／ [CPE出荷品](depot.zip) ／ [比較結果](results.json) ／ [再生4件・実発注1件の台帳](traces.zip) ／ [統合後の別発注](regression/cli.zip)

[既知の原応答](../e11/traces.zip)を使う比較と実発注は別。独立検査の入力は非公開。生成コードは未信頼として扱い、実行は専用の隔離検査器に限定する。

| 照合範囲 | 記録 |
|---|---|
| Python 3.12.3、3.14.11、任意依存を含む環境で各169テスト | [3.12](regression/3.12.3.log) ／ [3.14](regression/3.14.11.log) |
| E1〜3の実発注、製品同一性、異常時の拒否・設備切替 | [実測](regression/e1-e3.log) |
| E4以降の保存記録、公開検査、出荷判定、E11〜13の再採点 | [順次実行](regression/regression.log) |
| CLIの追加照合を含むE13再検証 | [監査](regression/verified.log) |
| E12・E11各完成版の独立配置での照合 | [切戻し](regression/rollback.log) |

過去の回帰には verify_worker_e5.py、replay_e4.py、replay_e5.py、audit_e6.py、previous_e8.py、previous_e9.py、audit_e9.py、audit_e10.py、previous_e11.py、audit_series_e10.py を使用。過去のLLM応答を再生する試験で推論設備の速度を再計測していない。E1〜3は e3_reproduce.sh と別保管のD01原表を使用した。
