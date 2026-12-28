# E192　生産準備の診断

[方法・範囲](../../docs/e192-protocol.md) ／ [判断](../../docs/e192.md) ／ [新規推論](pilot.json) ／ [封印後の集計](pilot-check.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

cpe-e192-v1を別展開し Linux x86-64、Python 3.12、libseccompの既存条件で確認する。生成コードを直接実行しない。

```sh
python3 -B cross_prepare192.py check records/e192/pilot.json | diff - records/e192/pilot.json
python3 -B verify_modeling.py e192
```

非公開照合は上記末尾に e190/exam を含む親を指定。再推論は別標本として E4_SERVER と E9_Q40 を設定し cross_prepare192.py run に空の保存先を渡す。停止時は同じ場所の確定済みの推論を再生して再開。全回帰にはE8のローカル依存環境と LITELLM_LOCAL_MODEL_COST_MAP=True を利用。歴代検証は全タグから ./verify_e192_series.sh 。切戻しは cpe-e191-v1 と当時の台帳を別展開。本番反映なし。
