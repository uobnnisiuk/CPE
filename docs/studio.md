# E45〜48　複数の資料から新しい成果物を作る研究用Core

[恒常指針](standing-research.md) ／ [全体の責務境界](e31-architecture.md) ／ [直近の採否](e48.md)

既存のクライアントフロント、サービスの受注、権限、出荷の既定値は変更していない。研究者は新しい作業域で、信頼した設定から明示的に呼ぶ。発注資料に実行モードや設備名は指定できない。

## 実際に扱える依頼

JSONの共通欄は kind、自然言語の request、名前と本文の辞書 files。内容は合計3,000文字、注文32,000バイトまで。ファイル名は実パスにせず帳票内のキーとして扱う。すべて英語の小規模な試験で、日本語や長文への転移を評価していない。

|製品|必要なもの|モデルが提案できる調査|合格について別に確かめること|
|---|---|---|---|
|[保守](../examples/e46/k2.json)|module.py の単一関数、補足資料、examples に利用者が報告した再現例|モデルが別の入力を設計し、既存版と案を隔離実行|同じ署名、公開例、非公開の機能・互換性試験。入力変異や許可外の構文も拒否|
|[執筆](../examples/e47/w3.json)|複数の短い資料と読者・目的|調査語から各原文の関連文を抽出|引用元と数値、内容の帰属・留保、意図への回答、読者への実用性|
|[論証](../examples/e47/m2.json)|主張や問いと見解を示す資料|具体例の数式2つを作り、値を分数で照合|仮定、論理の飛躍、反例の成立や等号条件などを依頼に応じて審査|

保守例の引数は文字列列か整数列を1つ。顧客に工程図や検査プログラムの作成は求めない。執筆の検索は英数字の語の重なりを使い、ヒットなしは不在の証明にならない。計算は整数リテラル、四則・括弧、0〜4乗、片側128文字、深さ16、分子・分母各1,024ビットまで。式をコードとして実行しない。いずれも提案は追加の要求や合否判定にならない。

## 判断と証跡

|論理要素|実装上の境界|
|---|---|
|L4・GOV|[実行入口](../cpe/studio/runtime.py)が設置側方式・設備・上限を凍結。入力、ソース、停止を再照合。未確定は .pending 内|
|L3・L2|[工程の構成](../cpe/studio/work.py)で仮説と手段を選択。許可対象の操作ごとに親版、入力、役割を記録し、順に実行。未完了操作もイベントに残す|
|L1・XRI・L0|[文脈と調査](../cpe/studio/instruments.py)から有界な要求だけを送り、[共通メーター](../cpe/generative/equipment.py)が推論を計上。生成コードの実行は Linux x86-64 の既存隔離検査器だけ。任意のツール登録や通信は付与しない|
|DB・IMP|G1は注文と版、G2は承認した工程、実行結果は instance、G3は稿と由来。全提案は追記イベント。[点検方法](../cpe/studio/experience.py)は観測した失敗の型から候補を抽出し、研究用の適用を設置側で決定。自動的には反映しない|
|QA・出荷|[工程外の技術検査](../cpe/studio/inspection.py)後は Review または Blocked。[別採点](../exam_studio.py)と意味審査の確定後に、[出荷処理](../studio_evidence.py)が凍結した証拠、許可、提供を記録|

E48の[別案照合](../cpe/studio/reconcile.py)は中間稿に依存しない文脈で、同じ軽量モデルから得た助言を使う。独立検査ではない。変更前に戻せるのは工程内だけ。独立QA不合格後に他の稿を無条件に出荷しない。最終的に正式な提供となるのは products 以下の確定した台帳である。

## 別環境で再実行する

Python 3.12または3.14、Linux x86-64、libseccomp.so.2。実推論時だけローカル設備が必要。[設置定義](../cpe/generative/llama.py)の q40 のモデルとサーバーを指紋照合する。外部APIの設定、モデル取得、常設サービスの変更は行わない。作業ディレクトリ、コード、研究担当者、非公開原票、Gitの基準版を信頼する単一利用者環境を想定。

```sh
git worktree add --detach ../studio48 cpe-e48-v1
cd ../studio48
python3 -B -m unittest discover -s tests
python3 -B studio_evidence.py check examples/e48 records/e48
python3 -B challenge_studio.py | diff - records/e48/challenges.json
python3 -B trace_studio.py | diff - records/e48/traces.json
```

新規推論は別の空の作業域を用意して次のように行う。作業域はリポジトリの外に置く。例はBash。新規の受注を1件だけ処理する場合も、承認したモードで produce を呼び、verify を別に実行できる。

```sh
export E9_Q40=/models/Qwen3-4B-Instruct-2507-Q4_0.gguf
export E4_SERVER=/opt/llama-b7100/llama-server
umask 077
area=$(mktemp -d)
python3 -B bench_studio.py examples/e48 "$area/live"
```

所定の検査資料を持つ評価担当者が生産を封印した後、別途次を行う。評価用ディレクトリに criteria.json の全件に対応する同名ファイルを置く。blind で作るキーには方式名・順番を含めない。同じ注文で同一内容の稿はまとめる。各審査者は方式・他者の判定を見ずに、全キーについて accept 真偽値と reason の文を記録する。原票のファイル名は exam と同じ親の review-a.json、review-b.json。既存原票を違う稿に転用できない。新しい審査者が同意する保証はない。

```sh
python3 -B studio_evidence.py blind examples/e48 "$area/live" "$area/exam" "$area/blind.json"
# 両審査者が原票を確定してから、評価側が一度だけ版を固定
python3 -B studio_evidence.py seal "$area/exam"
python3 -B studio_evidence.py grade examples/e48 "$area/live" "$area/exam" "$area/qualified"
python3 -B studio_evidence.py check examples/e48 "$area/qualified" "$area/exam"
```

E48では blind.json、両審査票、reviews.sealed.json と exam を同じ作業域内に保持する。確定後の変更は拒否する。やり直しが必要な場合も元の記録を残し、新規の評価用作業域に分ける。E45〜47には seal 操作がない。

非公開資料なしでの check は原文、推論要求、応答記録、工程・独立技術検査、出荷証跡の再生と票の整合性検証に限る。非公開試験や意味審査そのものは再現しない。最後の引数を指定すると非公開の保守試験を再実行し、匿名評価票との結合も再確認する。2者ともAIで共通の見落としがありうる。発注者の検収や人間による専門審査とは区別する。指紋は台帳の版を識別し、操作者の認証や電子署名を代替しない。

切戻しには別の作業域に cpe-e44-v1 または各工程のタグを展開し、当時のデータを当時の版で監査する。過去の成果や進行中の注文に対して既定方式を上書きしない。
