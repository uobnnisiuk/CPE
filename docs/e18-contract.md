# E18　計画実績照合から限られた調査枠の選定まで

「調査区、材質別に回収点数の計画実績を照合し、調査工数の上限15、40で調査対象の差異絶対値の合計を最大化する選定案を作成してください。」

文法は「{keys}別に{column}の計画実績を照合し、{cost}の上限{limits}で調査対象の差異絶対値の合計を最大化する選定案を作成してください」。末尾の「。」と先頭の「添付CSVから、」は任意。空白は除去。添付ZIPにplan.csv、actual.csv、effort.csvの3表。keysはE15と同じキー1〜2列（読点区切り）。columnはE15と同じ計画実績列。costはeffort.csvの工数列。指定列名すべて異なり、既存COLUMNに一致、「の上限」「別に」「で」を含まない。全表の全列名は同COLUMN、「別に」を含まない。E15同様の予約語と曖昧な先頭指定は拒否。上限はE17と同じ。原表はE15と同じ規約で計画と実績を集計、和集合を対象に照合。effort.csvはkeys列と正の消費列（半角1〜9桁整数）を含みこの和集合と完全に一対一、過不足・重複不可。キーの組は全体で1〜128件。出力はE15の3製品とE17の3製品の計6ファイル。

* comparison.csv、review.csv、brief.txt はE15で全製品を指定した結果と完全一致。片側欠落の0も要確認。
* choices.csv、scenarios.csv、decision.txt はE17で全組を候補とし、価値を各組の集計後の差異の絶対値、消費量を工数とした結果。IDはキーの配列をjson.dumps(key, ensure_ascii=False, separators=(",",":"))とした文字列。選定の辞書順はこのJSON文字列に適用。decision.txt内の列名は固定でidが「照合キー」、scoreが「差異絶対値」、costが実際に指定した列名。選定は調査案に限り、欠測値の原因を推定しない。

G1 contract は kind="investigation", plan="plan.csv", actual="actual.csv", effort="effort.csv", groups=keysの配列, column=計画実績列名, cost=消費列名, limits=整数の配列, products=["brief.txt","choices.csv","comparison.csv","decision.txt","review.csv","scenarios.csv"]。

受渡し試験後の補足。costには選定用の固定ラベル「差異絶対値」「照合キー」を使えない。入力と製品の総量には既存の制限が適用される。展開後の原資料が20万バイト以下でも、長い複合キーを多数の条件で重ねて出力し、6製品計50万バイトを超えた場合は一括で拒否する。
