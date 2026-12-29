# E205　通常の局所制作を保持し、残った材料で補う

[主試験](../../docs/e205-protocol.md) ／ [実測と採否](../../docs/e205.md) ／ [受入](results.json) ／ [対比較](capacity.json) ／ [独立成立の変化](movement.json) ／ [改変検出](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)

3注文・2方式・2 seedの全12運転をZIPで保持。正式出荷したのは蝶の入場券の [unit 71](products/baseunita/q1/runs/dispatch/library.py.txt)、[unit 83](products/baseunitb/q1/runs/dispatch/library.py.txt)、[join 71](products/basejoina/q1/runs/dispatch/library.py.txt)、[join 83](products/basejoinb/q1/runs/dispatch/library.py.txt)。不合格稿や未検査のコードを含むため直接実行しない。

[補足診断](pairing.json)は、通常制作の2系列を組み直した previous（既知）と relations（新規）、関数単位の到達範囲を調べた coverage（既知）と ceiling（新規）の公開判断、各ファイル名に -score を加えた独立成立数から集計する。外から選んだ反例と呼出先の比較は[clock](clock.json)。いずれも独立検査を再選定や納品に使わない。

Linux x86-64、Python 3.12、libseccomp、全タグのあるクローンで照合する。

```sh
python3 -B verify_modeling.py e205
python3 -B study_pairing205.py records/e205 | cmp - records/e205/pairing.json
python3 -B study_clock205.py | cmp - records/e205/clock.json
```

権限のある担当は過去分を含む独立記録の親で `python3 -B verify_modeling.py e205 "$EXAMS"` を実行する。全公開系列は `./verify_e205_series.sh`。E204固定版単体の系列入口にはE203の呼出し漏れがある。E205で直した。旧版から再生する場合は `python3 -B verify_modeling.py e203` も行う。

別の実運転は[既存手順](../../docs/studio.md)でe48をe205に置換。標準設備と本番に変更なし。切戻しは cpe-e204-v1 と元の台帳を別展開。全回帰の環境はE194と共通。初回は両版とも実験区の登録数56を期待した1件で停止判定。既存56条件を維持し新2条件とseedを確認する試験へ修正し、同じ生産コードで各1,042件を再実行した。
