# E11　実生産の記録

[判断と制約](../../docs/e11.md) ／ [全群と注文別実績](results.json) ／ [全20件の封印台帳・採点・設定](traces.zip) ／ [回帰と再採点](regression/)

| 発注 | q40/literal | q40/plain |
|---|---|---|
| 買物 | [初版](products/baseline-basket.zip) | [初版](products/candidate-basket.zip) |
| 美術館 | 未出荷 | [修復後](products/candidate-museum.zip) |
| 放送枠 | [初版](products/baseline-radio.zip) | [修復後](products/candidate-radio.zip) |
| 収録枠 | 未出荷 | 未出荷 |

既知課題の製品は [plain](products/plain-canvas.zip) と [example](products/example-canvas.zip)。未出荷品を製品扱いしない。生成コードは未信頼の入力。検査時は[専用環境](../../docs/e11-service.md)でリポジトリ直下から python3 -B audit_e11.py を実行する。保管者による原票からの再採点と公開履歴の照合は別。採点用入力と操業資料は含めない。
