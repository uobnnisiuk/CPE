# E194　選定と適用の診断、設備の照合

[事前条件](../../docs/e194-protocol.md) ／ [実測・採否](../../docs/e194.md) ／ [選定と判断](sessions.json) ／ [適用後の照合](transfer.json) ／ [設備の観測](equipment.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

判定前に選定・適用の全応答を固定した。記録には撤回案や誤りも含む。新規の受注・出荷はない。生成コードは直接実行しない。Linux x86-64、Python 3.12、libseccompでcpe-e194-v1を別展開し、次を実行する。オンライン検索、実推論、CADの起動は不要。

```sh
python3 -B cross_demand194.py check records/e194/sessions.json | diff - records/e194/sessions.json
python3 -B inspect_cli194.py check records/e194/equipment.json
python3 -B verify_modeling.py e194
```

設備は保存した観測から集計と記録の整合を再現する。別保管の e186・e187・e189 の各examを含む親を指定して python3 -B verify_modeling.py e194 "$EXAMS" で適用後の独立照合も再生できる。歴代の公開検証は全タグを保全したクローンで ./verify_e194_series.sh 。全回帰はE8のローカル依存と LITELLM_LOCAL_MODEL_COST_MAP=True を利用。

別標本の再推論は指紋照合済みの E9_Q40 と E4_SERVER を設定し cross_demand194.py run に空の保存先を指定。中断時は同じ場所で保存済みの応答を再生して続行。設備の再観測には別途、信頼済みのローカル環境で inspect_cli194.py observe を用いる。版とヘルプの照合のみ。切戻しは cpe-e193-v1 と当時の台帳を別展開。常用設備への反映なし。

[全7組での追加診断](titles.json)・[決定表](branches.json)・[選択肢の限界](limits.json)・[追加seed](repeat.json)・[対応する再測定](repeat-check.json)も上記の verify_modeling.py に含む。追加診断の個別再生はそれぞれ cross_titles194.py check と cross_repeat194.py check に記録を渡す。新規推論は各 run に互いに異なる空の保存先を指定する。study_limits194.py は全案の固定後にだけ別保管の資料の親を指定して実行する。出荷判定・運転への接続なし。
