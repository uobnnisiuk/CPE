# 引継ぎと検証報告

## 状態

初号機 cpe-starter-v1（d73c7de）、操業後の L1 レシピ coverage（実装 b0144da）、4対の判定、および切戻しの再生を完了。研究用のローカル CLI であり、常駐サービスや自動研究ジョブはない。既存システムへの導入や設定変更は行っていない。直近の持続状態はこの Git 履歴と records。新規運転は [README](README.md)、技術的留保は [報告書](docs/research.md) を参照。

## 再現経路

Linux、Python 3.12.3、Git 2.43.0、POSIX シェル、tar、cmp、mktemp。Git の完全履歴とタグを使う。信頼するローカルリポジトリで実施する。

```sh
git rev-parse cpe-starter-v1^{commit}
sh integration.sh
python3 -B compare.py review-e1 --candidate b0144daa2196ddb85d01fa74535b29ccb73c29a2
```

integration.sh は A → B → A を新しい一時領域に展開する。停止・復旧・棄却の検証を含む。Git の作業ツリーは巻き戻さない。compare.py は未使用のディレクトリを指定する。測定値と時間に基づく採否は実行環境で変動し得る。履歴を調べる場合は [事前条件](docs/experiment.md)、[実装版](records/e1/conditions.json)、[比較](records/e1/decision.json)、[追加確認](records/e1/canary.json)、[採否](records/e1/outcome.json) を順に参照する。ローカル運転を戻すには --strategy を外し、初号機自体を再現するには別ディレクトリでタグを展開する。

## 独立検証と証拠の射程

* [初号機記録](records/starter/README.md) は A〜D と元コミットを対応付けている。停止したロットと上限切れのロットには受入・許可・提供の三ファイルがない。既知良否の試験で原文・合計・担当・順序の変異や検査基準欠落等を扱った。
* [統合ログ](records/integration.log) は b0f6978 の integration.sh 実行。初号機18テスト、改善版20テストが合格し、ops を各版と切戻し後の計3回再生した。3回とも [操業時の製品](records/operation/runs/ops/delivery.json) と cmp が一致。実験8実行の保存物も一つずつ独立照合し、4対のバイト一致を確認した。
* 生産アルゴリズムから分離して作成した cpe/inspector.py が各出荷前に検査した。さらに verify.py は工程モジュールを import せず、要求・正解からの製品再構成、台帳・版参照・設備応答・状態遷移の整合を確認した。実装者とは別の同系統AIによるレビューでは、モデルの尤度積からの別計算と記録された採否の再集計でも一致した。後者はレビュー時の単発確認であり、verify.py に学習再現を含めていない。
* 独立性の範囲は別実装、別プロセス、同系統の別AI作業者。異種モデル・第三者の人間・別物理ホストでの確認は実施していない。正解表の意味の正しさと証跡の真正性は信頼境界に含む。全運転モードや無人の本番運用を承認する結果ではない。

## 保全と再開

内部引継ぎ原資料は保管者の作業領域に隔離し、同梱のハッシュ表で検査する。再配布用コードの依存に含めない。[対応表](docs/design.md) に図書の識別子を残した。次の研究では既存タグと測定値を動かさず、新しい入力と採否条件を別コミットに固定し、新しい出力名を使う。
