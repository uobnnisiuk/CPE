# E58　実験方法の再構成と適用限界

[事前条件](../../docs/e58-protocol.md) ／ [研究報告](../../docs/e58.md) ／ [作業域](../../docs/workspace.md) ／ [既知の対照](../e58x/README.md)

- [実注文](../../examples/e58/estimate.json) ／ [通常](wide.zip) ／ [経験で構成](transfer.zip) ／ [実験を再構成](workshop.zip)。各ZIPにG1、承認した操作、推論、観測、G3の全稿と検査を収録。提供の有無は[独立判定](results.json)を参照。
- [資源と先頭一致](comparison.json) ／ [構成](assembly.json) ／ [既知・未使用で実際に作動した分岐と事後点検](assay.json) ／ [異常試験](challenges.json) ／ [3.12](python312.txt) ／ [3.14](python314.txt)。

cpe-e58-v1 を隔離展開し、ルートで実行する。モデルを起動せず製造と技術検査、判定と提供の整合を再現できる。Linux x86-64、libseccomp、Python 3.12または3.14を使用。

```sh
python3 -B learn_methods.py | diff - cpe/studio/methods.json
for era in e58x e58; do
  python3 -B studio_evidence.py check examples/$era records/$era
  python3 -B study_freedom.py records/$era | diff - records/$era/comparison.json
  python3 -B challenge_workspace.py $era | diff - records/$era/challenges.json
  python3 -B audit_assembly.py $era | diff - records/$era/assembly.json
done
python3 -B audit_assay.py | diff - records/e58/assay.json
python3 -B study_e56_e58.py | diff - records/e58/cycle.json
python3 -B -m unittest discover -s tests
```

独立受入を再生するときは check の末尾に各回の非公開 exam を指定する。親に審査票・封印も必要。軽量モデルでの再生産は[運転手順](../../docs/studio.md)で e48 を該当の版に変え、別の新規作業域を使う。モデル出力は再実行時に変わり得る。切戻しは cpe-e57-v1 か、着手前の cpe-e55-v1 の別展開と対応台帳で実施する。
