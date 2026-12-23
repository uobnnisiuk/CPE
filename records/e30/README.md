# E30　製品・検証記録

[研究報告](../../docs/e30.md) ／ [手順](../../docs/e30-service.md) ／ [方式の選択結果](decision.json) ／ [全注文](results.json) ／ [注文を除外した評価](learning/validation.json) ／ [探索費](learning/cost.json)

条件付き採用する第2版の [見本市の引き継ぎ](products/revised-staff.zip)・[渡し船の取材対照表](products/revised-interview.zip)。[方式別の提供品](products/) は出荷に至ったものだけ。台帳のZIPには不合格の candidate.zip も含む。

|実行記録|版|
|---|---|
|[検索](index.zip)|文書一対一割当のみ|
|[全文読解](reader.zip)|固定の軽量モデル|
|[第2版](revised.zip)|[E29で取得した条件](../e29/learning/policy.json)|
|[選定版](selected.zip)|[今回取得した条件](learning/policy.json)|

各台帳は times.json、assessment.json、runs 以下の封印記録を含む。時間は ns。elapsed_ns は外部再採点、wall_ns は受付から提供可否の確定まで。startup_ns は別計上。未出荷の試作に再利用可能な許可はない。

## 回帰と再現

- [Python 3.12.3](verification/3.12.3.txt)、[3.14.11](verification/3.14.11.txt) で依存関係照合と unittest discover -s tests 各288件合格。合成異常試験と実生産は分離した。
- [E1〜3](verification/e1-e3.txt) は e3_reproduce.sh で版 1efb049 とE2を隔離実行。既存業務、交換、異常、拒否、出荷物の一致を検証した。
- [E4〜19](verification/regression.txt)、[E20〜23](verification/recent.txt)、[E24〜26](verification/previous.txt) は保存記録の再演、受入判定、資産・由来と消費の照合を含む。過去の失敗結果も当時の判定どおりに再現した。実推論の全再実行ではない。過去の再演用コマンドは [E26の記録](../../docs/e26-regression.md) も参照。
- [E27〜30](verification/papers.txt) は公開記録再演と別保管の原本による独立再採点。学習に使った集計と提案も再生成した。個別の審査範囲は非公開。
- [現行版の再検証](verification/operational.txt) は全63実行の推論応答を当時と同じ入力・資源で再生し、診断・選択・出荷・消費を照合。うち16注文の検索・読解の対から、設置用の改善処理を通して同じ配分規則と選択点を取得した。再検証した台帳を使用したため、参照元の版は異なる。
- [設置用CLIの実推論](verification/release.txt) は既知の見本市注文で再生産。新たな比較には含めない。verify の計時は応答再生であり、本来のモデル速度を示さない。
