# E9　実機比較の保存記録

[判断と失敗の分析](../../docs/e9.md) · [事前条件](../../docs/e9-plan.md) · [追加試験の範囲](../../docs/e9-recast.md) · [注文と採点](../../docs/e9-grading.md) · [追試](../../docs/e9-service.md)

## 独立検査を通過した製品

各ZIPは CPE が生成・封印・出荷した solution.py。展開後の実行は検査時と同等に隔離する。公開・非公開例への合格であって、任意の入力に対する正しさや一般環境での安全性までは保証しない。

* 新規比較の q40/whole　[east](products/east.zip) · [fleet](products/fleet.zip) · [grove](products/grove.zip) · [harbor](products/harbor.zip) · [ivory](products/ivory.zip) · [jetty](products/jetty.zip)
* 既知選抜の q40/whole　[tango](products/tango.zip) · [umber](products/umber.zip) · [willow](products/willow.zip)
* 既知の追加試験 q40/recast で新たに通った [violet](products/violet.zip)

[traces.zip](traces.zip) は監査専用。選抜16件、本比較12件、既知の追加4件を格納。独立判定で失格したものや未承認の途中案も含む。各群の installation.json にコード版・実機設定・起動時間、time.jsonl に要求読取りから確定までの実測、grade.json に事後採点を保持。runs 内の各 manifest で当時の目的、3種のGraph、実行、イベント、製品や出荷許可を照合する。操業資料は収録していない。

[results.json](results.json) は全注文、初版・最終判定、費用、選抜、差分の集計。known・final・followup を分けた。numeric_pass は数量条件のみ。[operations.json](operations.json) は操業由来の別実験の匿名集計。reserve は通信異常で実測できなかった出力の上限で、output_tokens に含む。未提供時の最終判定は NotRun。元の資料、台帳、非公開採点例は保管者のみ扱う。

## 再検証

リポジトリ直下で `python3 -B audit_e9.py` を実行する。固定版と現行版での保存応答の再生、公開検査、費用、出荷、独立採点記録と製品の突合を行う。履歴とタグを含む作業コピーが必要。新しい推論や非公開検査の再採点は別手順。

* [事前の課題照合](regression/order-check.log) · [非公開例を含む再採点](regression/audit.log) · [最終コードの実機CLI](regression/cli.log)
* [Python 3.12](regression/py312.log) · [Python 3.14](regression/py314.log) · [E1〜E3](regression/e1-e3.log) · [E4〜E7](regression/e4-e7.log) · [E8を現行版で再生](regression/e8.log) · [E8への切戻し](regression/rollback.log)
