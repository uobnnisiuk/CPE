# E7　NetworkX による L2 の工程選択

[比較条件](e7-protocol.md) · [E6 の権限と版の境界](e6-graph.md) · [実装](../cpe/generative/external_graph.py) · [単体試験](../tests/test_external_graph.py)

設置側が `networkx` を選んだときだけ、L2 の次工程の選択を交換する。標準方式は外部ライブラリなしで動く。注文や生成応答からモジュールを指定する入口はない。

## 実行契約

1. `execute(steps, schedule, visit)` は承認済み G2 の工程名と依存辺を NetworkX の `DiGraph` に移す。工程集合、順序の重複、依存先の存在と前後関係を最初に照合する。
2. 各回、残ったグラフで [topological_generations](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.dag.topological_generations.html) の先頭の集合を求める。すべての先行工程が済んだ候補のうち G2 で最も早い一つを選び、同じスレッドで `visit(工程名)` を呼ぶ。正常に戻ったらその頂点と接続辺を削除し、次の候補を計算する。例外はそのまま上位へ返す。並列化、自動再試行、別方式への切替はしない。
3. G2 と親版の再照合、作業指令、状態と記録、修復、予算、停止は CPE に残る。`qa` も一度だけ通知し、独立検査と出荷許可は従来の担当が行う。グラフに要求文、コード、検査結果、設備資格を格納しない。

E6 の小規模な DAG に合わせ、合流を含めて毎回候補を求め直す。1 ワーカーで同じ順序を保つため、分岐による時間短縮は見込まない。導入時の読み込みとグラフ操作に要する時間も比較に含める。

## 外部依存と点検

* [NetworkX 3.7 の wheel](https://pypi.org/project/networkx/3.7/#files) を固定した。[署名タグの参照先](https://api.github.com/repos/networkx/networkx/git/tags/c7845e90bc0c5b9f470b9a3695256bdbf3b38bd6) は [49ca2290b80c1389eb4d8d8e49dcba73f8fec016](https://github.com/networkx/networkx/tree/49ca2290b80c1389eb4d8d8e49dcba73f8fec016)。配布物の Python ファイル 583 個と [BSD-3-Clause の許諾文](https://github.com/networkx/networkx/blob/49ca2290b80c1389eb4d8d8e49dcba73f8fec016/LICENSE.txt) は当該コミットとバイト一致。外部コードの同梱はない。
* [必須の追加パッケージはない](https://networkx.org/documentation/stable/install.html)。配布メタデータの対応範囲は Python 3.12 以上で 3.14.1 を除く。隔離した CPython 3.12.3 と 3.14.11 で下記の試験と依存検査を実施した。
* [バックエンドの探索](https://github.com/networkx/networkx/blob/49ca2290b80c1389eb4d8d8e49dcba73f8fec016/networkx/utils/backends.py) は import 時に登録先を呼び出し得る。`check()` は import 前に版、読込先、登録を調べる。配布元の試験用 `nx_loopback` を除く登録や `networkx.backend_info` があれば停止する。アルゴリズムの実行先は `networkx` に固定した。
* 導入時に wheel の SHA-256 を照合する。使用中の Python 環境とライブラリは信頼境界に含まれる。単体試験で新規プロセスの import と工程選択を監査し、Python のソケット操作と子プロセス起動のイベントは 0 件だった。OS 全体の通信監査や全 API の動作保証は行っていない。

リポジトリ直下での単体試験手順。外部取得は依存導入の 1 回だけで、試験は推論設備を使用しない。

```sh
envdir=$(mktemp -d)
python3 -m venv "$envdir"
py="$envdir/bin/python"
printf '%s\n' 'networkx==3.7 --hash=sha256:e3fd2c13a7814cee3746340d8d7f8598a67f16a58bf47fb7f8793fab6efca1b0' > "$envdir/graph.txt"
"$py" -m pip --disable-pip-version-check install --no-deps --only-binary=:all: --require-hashes -r "$envdir/graph.txt"
"$py" -m pip check
"$py" -B -m unittest discover -s tests -p test_external_graph.py -v
```

全 7 件の実行を確認する。外部依存がない環境では 2 件を実行し、ライブラリを要する 5 件をスキップする。更新時は版、許諾、配布物、登録の扱いを再点検し、合流、例外時停止、QA と出荷の回帰を確認する。戻す際は標準 L2 を選び直し、新しい注文 ID で実行する。
