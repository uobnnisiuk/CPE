# E33 記録

全12試行の判定・資源集計は results.json。fresh.zip と reuse.zip に確定台帳と再現用の記録、products に納品物。python3 -B audit_folio.py 33 が登録からの履歴を再構成し、実装の版を合わせて再生する。全Git履歴が必要。管理下では --held 審査表パス で別実装による採点も実施。再生産は2fa7b17でE32と同じ設備を設定し python3 -B bench_transfer.py 新規出力先 審査表パス。秘密の審査表と公開資料の対応は examples/e33/manifest.json に固定。
