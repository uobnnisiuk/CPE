"""Source perspective hints for Japanese records. These cannot qualify a citation."""
import re
import unicodedata

from ..plant import version

# Only aggregate category names leave the observation process. No task or product IDs.
CUES = {
    "former": "以前|昨年|昨季|前回|前年度|旧版|旧規|旧手順|一昨年|過去|かつて|当時|従来|前年|昨期|旧来|改定前|変更前",
    "tentative": "素案|草案|初稿|試案|原案|検討中|提案|未定|見送り|取下|取り下げ|廃案|却下|未採用|保留|たたき台|暫定|白紙|不採用|案を|案で|案として|案$",
    "trial": "試行|リハーサル|模擬|予備|試作|仮設|仮運用|実験|試験",
    "voice": "希望|要望|意見|感想|アンケート|聞き取り|指摘|苦情|不満|ほしい|欲しい|求めた",
    "adopted": "正式|合意|決定|確定|採択|採用|最終|現行|改訂版|改定後",
}
SCOPE = version(["folio-perspective-v1", CUES])


def marks(text):
    normalized = unicodedata.normalize("NFKC", text)
    return {key for key, pat in CUES.items() if re.search(pat, normalized)}


def observe(order, picks):
    sources = {s["id"]: s for s in order["sources"]}
    rows = []
    for slot, ref in picks.items():
        question = order["sections"][int(slot[1:])-1]
        asked = marks(question["question"]) | marks(question["heading"])
        src = sources[ref]
        found = marks(src["origin"]) | marks(src["text"])
        different = found - asked
        warnings = {"scope/"+tag for tag in different}
        if different & {"former", "tentative"}:
            warnings.add("scope/version")
        if different & {"former", "tentative", "trial", "voice"}:
            warnings.add("scope/perspective")
        rows.append((ref, sorted(warnings)))
    return rows
