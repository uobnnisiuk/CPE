# E209　区間報告と有効期間

[事前条件](../../docs/e209-protocol.md) ／ [実測](../../docs/e209.md) ／ [校正](calibration.json) ／ [正式受入](results.json) ／ [全対比較](capacity.json) ／ [途中稿](movement.json) ／ [改変検出](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

[出荷](products/)は1注文の開始71、両方式。ZIPは失敗を含む封印された4運転。生成物を直接実行しない。[区間の寄与](probe.json)と[対照](probe-score.json)は該当する操作なし。

既知診断はいずれも出荷しない。音量ほかの[操作](intervals.json)と[判定](interval-score.json)、乾燥棚の[支援](lifetime.json)と[照合](lifetime-score.json)。未使用評価終了後の[4Bによる式](window.json)と[照合](window-score.json)、[既存式と集約の候補](blocks.json)と[判定](blocks-score.json)を別に保管。

Linux x86-64、Python 3.12、libseccompと全タグがあるクローンで検証。追加推論なし。

```sh
python3 -B verify_modeling.py e209
python3 -B study_span209.py report records/e209 | cmp - records/e209/capacity.json
python3 -B study_blocks209.py | cmp - records/e209/blocks.json
```

全公開系列は `./verify_e209_series.sh`。権限のある担当はE208を含む独立記録の親で `python3 -B verify_modeling.py e209 "$EXAMS"`。再運転は[既存手順](../../docs/studio.md)のe48をe209に置換。切戻しは cpe-e208-v1 と元の台帳を別展開。全回帰の環境はE194と共通。
