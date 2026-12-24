# E55　局所修正が選ばれた既知の2件

[事前条件](../../docs/e55-protocol.md) ／ [実行記録](rebuild.zip) ／ [判定](results.json) ／ [工程と実績](comparison.json) ／ [各稿の追加検査](revisions.json) ／ [異常試験](challenges.json)。提供0件。

[主試験](../e55/README.md)の check、study_freedom、challenge_workspace では e55 を e55x に変更する。同じタグで次も照合する。

```sh
python3 -B verify_edits.py | diff - records/e55x/revisions.json
```

比較元の製造記録の再生には cpe-e54-v1 を使用する。追加検査は E53 で作成した公開の境界例を使用し、採点や修正に戻さない。
