# E3 再現・連携・配備・切戻し

EVOのサービス操作、設定変更、ポート使用は行っていない。ここで確認した境界はローカルCLIとPythonのワーカー。既存HTTP実装と実機切替は配備担当者が別工程で確認する。

## 1. 再現

Linux、CPython 3.12.3、標準ライブラリ（SQLite、fcntlを含む）、Git、POSIXシェル、tar、cmp。完全履歴とタグを取得し、信頼するチェックアウトのルートで実行する。通常利用に通信、モデルダウンロード、資格情報は不要。

```sh
git rev-parse 'cpe-e2-v1^{commit}' 'cpe-e3-v1^{commit}'
git diff --exit-code cb39c8a cpe-e3-v1 -- cpe tests examples verify.py
python3 -B -m unittest discover -s tests -v
python3 -I -B audit_e3.py records/e3
python3 -I -B verify.py records/e3/runs/ops-coverage examples/ops.json examples/ops.gold.json
sh integration.sh
```

上記は非公開の原料なしで実行できる。integration.sh は過去の基準版同士を検証する。E3によるE1経路変更があるので、履歴上の同一性確認は E1 タグに固定した。現在のE1能力はE3自身の回帰生産で確認する。

全実験には、E2で保全したデモ入力ZIP（SHA-256 `a986614d0516e2fcc16707d12a71643618544b0f9081152e2b037978380dafda`）を用意する。原本は公開しない。比較実行先は未使用名を指定する。

```sh
src=/path/to/CPE_demo_D01_input.zip
work=$(mktemp -d)
sh e3_reproduce.sh "$work/experiment" "$src" cpe-e3-v1
python3 -I -B audit_e3.py "$work/experiment/results"
```

各版を新しい場所に展開し、38発注、E3とE2の全試験・発注・検証、未対応要求の拒否、E1全8件のバイト比較、台帳監査を順に実行する。実験中の入力コピー・生産台帳は指定先に残るためアクセスを制限する。再現対象は成果物・検査・切替・終了条件。時間と時間を含む台帳ハッシュは実行ごとに変わる。測定時の実装を指定する場合は最後の引数を `cb39c8a` とする。

## 2. 発注インターフェース

[E2の引数、受理する自然言語とファイル制限](e2-service.md) を維持。入力ロットと正解が揃う開発票は既存の `python3 -B -m cpe run` と `verify.py` へ。自動方針の自然言語と添付は下記へ。IDは英小文字で始まる英小文字・数字・ハイフンの64字以内。シェル展開せず引数配列で起動する。オペレーターが設定する Controls はUI、添付、モデル出力から設定させない。

```sh
q='部門別に金額の合計をCSVで作成してください。'
python3 -B -m cpe.orders submit e3-demo --request "$q" --attachment examples/expense.csv --policy auto
python3 -B -m cpe.orders verify e3-demo --request "$q" --attachment examples/expense.csv
python3 -B -m cpe.orders review e3-demo
```

| 状態・履歴 | サービス側の処理 |
|---|---|
| 終了0、Delivered | 実行ID、タグ、要求全文、添付版、実績、sha256を保持。提供前に同じID、同じ入力、同じコード版でverify |
| 終了0、Verified | run と package が先のIDとsha256に一致し、実際に返すZIPも同一ハッシュの場合だけ権限のある発注者に提供 |
| 終了2、Blocked / Exhausted | phase、reason があれば記録。許可なし。未対応・適合設備なしと試行上限を区別。同名再投入や別注文への自動振替をしない |
| 異常終了、応答不正、状態不一致、台帳欠落 | 提供禁止。終了前にファイルが見えても提供しない。履歴と実行IDを隔離照合し、新規IDで再投入する |

`.cpe/runs/<id>/delivery.zip` は従来通り。内部では同じファイルシステム上の `.cpe/.pending/<id>` に組み立て、封印・境界再確認後にディレクトリを移す。未確定領域はサービスの読取範囲から除外する。異常停止時に残ったIDは予約済み扱い。手動で runs へ移さない。証跡を保全し、原因調査後も再生産には新IDを使う。親ディレクトリの同期が失敗した場合も正常終了と verify の両方を要求する。

外側のJSONには実績と納品参照を維持。内部G2に設備台帳・検査計画、G3に実設備と列挙した呼出、evidenceに複数検査を加えた。内部の単一 method 欄に依存する連携はタグ別に読み分ける。入力の版にはコアと注文モジュールも含む。E2履歴の再検証はE2タグで行い、過去の証跡を上書きしない。

## 3. 別工程での移行

1. 現行サービスの版、設定、ルーター、作業領域、停止ラッチ、履歴の参照を記録する。E3を別コード配置先、別の限定権限・作業領域に展開する。コードを読取専用にし、信頼したモジュール検索パスで起動する。旧版の設定や推論サービスを変更しない。
2. 本番切替を無効のまま上記再現とUIの対応を確認する。実行は領域ごとに1件。30秒は許可境界の期限、検査器は各5秒、設備呼出上限256回。外側でもプロセス・資源を監督する。ファイルシステムのロック、ハードリンク、同一ボリューム内のディレクトリ移動を確認する。
3. 配備承認後に限定した新規注文から切り替える。処理時間、手直し、復旧、検査失敗、停止、履歴整合、受入率を監視する。秘密情報・注文入力・履歴を自動公開しない。承認がない限り研究版の検証までとする。

## 4. 切戻し

新規振分けを停止し、E3専用領域で `python3 -B -m cpe stop` と `python3 -B -m cpe status` を実行。停止確認まで実行中の純粋計算が継続し、先に確定した提供物は回収されない。未確定品を隔離し、元のコード・ルーター・履歴参照へ戻す。E2 の実体は 8540af12ef5909913fca28aa7a46982e8c1b91e7。E3の作業領域を流用しない。旧版専用の空領域で確認する例を示す。

```sh
old=$(mktemp -d)
git archive cpe-e2-v1 | tar xf - -C "$old"
cp "$src" "$old/source.zip"
(cd "$old" && sh e2_reproduce.sh source.zip)
cmp "$old/.cpe/runs/maintenance/delivery.zip" records/e2/runs/maintenance/delivery.zip
cmp "$old/.cpe/runs/expense/delivery.zip" records/e2/runs/expense/delivery.zip
```

確認済みの切戻しは[隔離コピーでの再生産](../records/e3/rollback.log)。E3の再開は原因解消・再受入後に同じE3領域で管理者が `python3 -B -m cpe resume` を行う。
