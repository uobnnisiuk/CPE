# E32 記録

results.json は全15試行。各方式のZIP内に準備・確定台帳と判定、products 内に実出荷物。diagnostic.json は過去資料での上限調査。公開合成資料のみ。独立審査用の許容集合は公開しない。

完全なGit履歴から python3 -B audit_folio.py 32 で保存した判断と実行記録を再生。管理下では --held 審査表パス で審査・独立採点も再計算。再生産は 0c066b1 でE30と同じ軽量設備を指定し python3 -B bench_folio.py 新規出力先 審査表パス。審査表は examples/e32/manifest.json と照合する。
