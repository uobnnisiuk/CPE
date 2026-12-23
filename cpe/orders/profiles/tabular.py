"""Common input grammar for the two current tabular families."""
import csv
import io

from ...plant import require
import re

COLUMN = r"[a-zA-Z_一-龥ぁ-んァ-ヶ][a-zA-Z0-9_一-龥ぁ-んァ-ヶ]{0,39}"
PREFIX = r"(?:添付(?:の)?(?:資料|ファイル|CSV)(?:をもとに|に基づき|から|の|で)[、,]?)?"
END = r"(?:を)?(?:作成|出力|生成|集計)?(?:してください|して下さい|して|をお願いします)?[。.]?"


def columns(text, pattern=COLUMN):
    names = next(csv.reader(io.StringIO(text, newline=""), strict=True), [])
    require(names and len(names) == len(set(names)) and
            all(re.fullmatch(pattern, n) for n in names), "invalid CSV header")
    return set(names)
