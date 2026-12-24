# E56　実機探索と再検証

[条件](../../docs/e56-protocol.md) ／ [研究報告](../../docs/e56.md) ／ [過去9組の再検証](history.json) ／ [現物](products/transfer/upgrade/runs/dispatch/module.py.txt) ／ [検査](results.json) ／ [全操作・全稿](transfer.zip) ／ [構成](assembly.json) ／ [既知例・追加検査](pilot.json) ／ [資源](comparison.json) ／ [異常系](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

cpe-e56-v1 を隔離展開し、ルートから実行する。

```sh
python3 -B learn_methods.py | diff - cpe/studio/methods.json
python3 -B studio_evidence.py check examples/e56 records/e56
python3 -B study_freedom.py records/e56 | diff - records/e56/comparison.json
python3 -B challenge_workspace.py e56 | diff - records/e56/challenges.json
python3 -B audit_assembly.py e56 | diff - records/e56/assembly.json
python3 -B audit_pilot.py | diff - records/e56/pilot.json
python3 -B -m unittest discover -s tests
```

公開再生は製造、技術検査、提供判断の整合を対象とする。非公開の検査を再生する場合は check の末尾に exam を指定し、同じ親に匿名票・封印を置く。再生時はモデル不要。再生産は[運転手順](../../docs/studio.md)で e48 を e56 に置換。切戻しは旧タグ cpe-e55-v1 とその台帳を別作業域で起動する。
