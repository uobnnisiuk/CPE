# E8　記録の索引

[研究報告](../../docs/e8.md) · [事前規則](../../docs/e8-protocol.md) · [再生方法](../../docs/e8-service.md)

## 実生産と探索

* [traces.zip](traces.zip) は合成業務の実機実行21件。calibration にE7標準3件、original に初期のDSPy単独2件、search に調整4件、final に独立比較12件。各 runs 以下に試行記録、成果物、検査結果、確定台帳を収録。生成コードは未信頼の資料として扱い、ホストで直接実行しない。
* [探索順位と費用](search.json)、[選出候補と第3試行の変化](contribution.json)、[実操業の匿名集計](direct.json)。最後の1件は別枠の1生成で、原記録は含まない。
* [全件の独立評価](results.json) の summary は失敗込みの合計、runs は注文別、agreement は単独と組込みの一致、criteria は事前規則の判定。元の採点は traces.zip の final 各方式の grade.json。非公開テストの入力・期待値を含めない。
* 組込みで出荷後に独立合格した製品は [寄付集計](products/integrated-acorn.zip)、[コンテスト集計](products/integrated-birch.zip)、[ケーブル切断](products/integrated-cedar.zip)。各ZIP内の solution.py は生成物の原本。外部単独は測定専用で出荷許可なし。
* [release.zip](release.zip) は停止伝達修正後の既知2件。sample の出荷と guide の上限停止を再確認。独立比較への追加や集計の上書きは行っていない。

CPE台帳では g1.json、g2.json、events.jsonl の順に要求版、設置構成、生成・検査・選択を追える。成功時は g3.json、evidence.json、gate.json、permit.json、delivery.zip を照合する。例えば final/integrated/runs/integrated-drift は候補3件から初版を選びながら、未達のため出荷を拒否している。候補の内容は Inference の message と response、生成コード版は Generated、公開例ごとの診断は Tested、報酬と選出番号は Selection と FinalChoice を参照する。

## 検証台帳

| 記録 | 確認事項 |
|---|---|
| [audit](regression/audit.log) | 探索の同一初期2案、原実装・組込み・E7基準の再生、許可照合、別保管の独立検査を含む再採点、修正後2件 |
| [停止伝達の修正前後](regression/guard.log) | 注入試験。設備停止、GOV停止、トークン枠の例外変換を修正。両Python版で各3エラーから全9件成功 |
| [実機再試験](regression/release.log) | モード、終了状態、推論数、壁時計秒 |
| [3.12](regression/py312.log) / [3.14](regression/py314.log) | 各132件。任意依存導入済みの隔離ワーカー |
| [通信・プロセス観測](regression/probe.log) / [再導入](regression/wheelcheck.log) | Python監査フックを使った合成試験。全ネイティブコードの無通信証明は範囲外。別環境でハッシュ固定wheelからの導入と公開再生 |
| [E1〜E3](regression/e1-e3.log) | 初期業務、D01と支出集計、拒否、設備交換と異常。E2への切戻し比較。旧試験のA/B記号はE8の比較方式と独立 |
| [E4〜E6](regression/e4-e6.log) | 隔離検査器、当時の指示・公開検査・受入記録・実績・出荷経路の再検証 |
| [E8での旧経路再生](regression/previous.log) | E7の20件と既知4件、E6の30件で同じ保存応答から同じ制御判断を再現 |
| [E7別領域への復帰](regression/rollback.log) | c410cae の記録、E6互換、123テスト |

実推論、保存応答の再生、障害注入は別々に集計した。旧版の生成物を現在のプロンプトで再生成したという意味ではない。
