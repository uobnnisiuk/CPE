"""Bounded lookup on reviewed local text. No source path or SQL from a model."""
from contextlib import closing
import re
import sqlite3

from ..plant import require, version

CAPABILITIES = {
    "branches": ("Compare overlapping conditions and exceptions. Distinguish when a rule "
                 "applies from what must then be true. Needs alternatives and their "
                 "conditions. Cannot generate missing options or verify calculations."),
    "dependency": ("Check whether changing a reported value with fixed inputs contradicts "
                   "a calculation. Needs a determining relation. Cannot establish a unique "
                   "answer for a free choice or evaluate which rule has priority.")
}
PIN = "f8b2b5a3bdbe3d4b5df7dc227aab2b76d17bd65bcccb40df99974397aec6b529"


def search(text, documents):
    """Closed corpus supplied by the host. Tied or empty evidence cannot select."""
    terms = []
    if isinstance(text,str) and len(text)<=160 and text.strip().lower()!="none":
        terms = list(dict.fromkeys(re.findall(r"[a-z]{3,32}",text.lower())))[:8]
    result = dict(terms=terms,rank=[],chosen=None,engine=sqlite3.sqlite_version,
                  corpus=version(documents),status="empty")
    if not terms:
        return result
    require(0<len(documents)<=24 and all(len(s)<=4096 for s in documents.values()),"reading budget")
    try:
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE VIRTUAL TABLE articles USING fts5(name UNINDEXED, body, tokenize='porter')")
            db.executemany("INSERT INTO articles(name,body) VALUES (?,?)",documents.items())
            query = " OR ".join('"'+w+'"' for w in terms)
            rows = db.execute("SELECT name,bm25(articles) FROM articles WHERE articles MATCH ? "
                              "ORDER BY 2,1",(query,)).fetchall()
    except sqlite3.Error:
        return dict(result,status="unavailable")
    result["rank"] = [k for k,_ in rows]
    if rows:
        if len(rows)>1 and rows[0][1]==rows[1][1]:
            return dict(result,status="tie")
        return dict(result,status="hit",chosen=rows[0][0])
    return result
