# E49　制約の監査と実生産

[報告](../../docs/e49.md) ／ [運転・審査の分離](../../docs/studio.md)

[通常](agent.zip)・[拡張](room.zip)の台帳と[独立検査](results.json)、[対応比較](paired.json)、[過去の消費](headroom.json)、[上限に達した要求の再試験](extended.json)。両方式とも提供品なし。未合格稿は台帳内の研究記録に限定する。

cpe-e49-v1 で Python 3.12 と既存の隔離設備を使う。

```sh
python3 -B studio_evidence.py check examples/e49 records/e49
python3 -B study_studio.py records/e49 | diff - records/e49/paired.json
python3 -B audit_headroom.py | diff - records/e49/headroom.json
python3 -B check_caps.py
```

上記は推論の再課金や再生成なし。check_caps は元台帳の推論との結合、計上と診断を再検証し、生成自体を認証しない。実機再試験は運転手順の e48 を e49 に変更。追加診断は同じ環境の空の作業域で `python3 -B extend_caps.py --root "$area/replay" > "$area/extended.json"`。旧記録の監査・切戻しには cpe-e48-v1 を別作業域に展開する。
