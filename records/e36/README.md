# E36　実証資料

[事前条件](../../docs/e36-protocol.md) ／ [報告と判断](../../docs/e36.md) ／ [注文別集計](results.json) ／ [初期化](init.json) ／ [標準](contrast.zip) ／ [再読](adaptive.zip) ／ [納品物](products/) ／ [探索3件](pilot.zip) ／ [IMP提案](proposal.json) ／ [探索費](cost.json) ／ [中断分](interruption.json)。

```sh
python3 -B audit_preview.py
python3 -B audit_interruption.py
python3 -B learn_reconsider.py records/e36 --verify
python3 -B audit_folio.py 36
```

Git履歴が必要。公開側は封印・工程・設備要求・審査・割当・独立QA・出荷・集計を再演する。中断分の公開検査は集計の照合に限る。非公開の基準と中断前の元台帳は分離。採点表を保有する評価者は最終コマンドに --held 審査表パス を追加して再採点できる。
