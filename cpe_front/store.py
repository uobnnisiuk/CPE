"""Append-only, revisioned snapshots; all application writes run in one short transaction."""
from contextlib import contextmanager
import sqlite3
import time
from threading import RLock

from cpe.plant import decode, digest, encode, folder, read, require, save_new, version


class Journal:
    def __init__(self, root):
        self.root = folder(root)
        self.blobs = folder(root/"inputs")
        self.mutex = RLock()
        self.db = sqlite3.connect(root/"front.sqlite3", isolation_level=None, check_same_thread=False)
        self.db.executescript("""
        PRAGMA synchronous=FULL;
        CREATE TABLE IF NOT EXISTS log(
            seq INTEGER PRIMARY KEY, id TEXT, rev INTEGER, prev TEXT, digest TEXT, entry BLOB,
            UNIQUE(id, rev));
        CREATE TRIGGER IF NOT EXISTS immutable BEFORE UPDATE ON log
            BEGIN SELECT RAISE(ABORT, 'append only'); END;
        CREATE TRIGGER IF NOT EXISTS retained BEFORE DELETE ON log
            BEGIN SELECT RAISE(ABORT, 'append only'); END;
        """)
        with self.transaction():
            previous = {}
            for ident, rev, prev, sha, raw in self.db.execute("SELECT id,rev,prev,digest,entry FROM log ORDER BY seq"):
                record = decode(raw)
                require(previous.get(ident, (1, "")) == (rev, prev) and digest(raw) == sha
                        and record["previous"] == prev and record["value"]["id"] == ident
                        and record["value"]["rev"] == rev, "履歴の版が一致しません")
                previous[ident] = rev+1, sha
            if not previous:
                self.append(dict(id="site", rev=0, stopped=False, generation=1, strategy="title-first",
                                 active=None), "system", "system", "init")
            require("site" in previous or not previous, "設定がありません")

    @contextmanager
    def transaction(self):
        with self.mutex:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield
                self.db.commit()
            except BaseException:
                self.db.rollback()
                raise

    def put(self, data):
        sha = digest(data)
        if not (self.blobs/sha).exists():
            save_new(self.blobs/sha, data)
        require(self.load(sha) == data, "添付の保存失敗")
        return sha

    def load(self, sha):
        data = read(self.blobs/sha)
        require(digest(data) == sha, "添付が変更されました")
        return data

    def current(self, ident):
        hit = self.db.execute("SELECT rev,digest,entry FROM log WHERE id=? ORDER BY rev DESC LIMIT 1",
                              (ident,)).fetchone()
        if hit is None:
            return None, ""
        rev, sha, raw = hit
        value = decode(raw)["value"]
        require(digest(raw) == sha and value["rev"] == rev and value["id"] == ident, "保存版の不一致")
        return value, sha

    def get(self, ident):
        obj, _ = self.current(ident)
        require(obj is not None, "対象が見つかりません")
        return obj

    def items(self):
        ids = self.db.execute("SELECT id FROM log WHERE id!='site' GROUP BY id ORDER BY max(seq) DESC")
        return [self.get(i) for i, in ids]

    def append(self, obj, actor, role, action, decision=None):
        past, prev = self.current(obj["id"])
        require((past or {"rev": 0})["rev"] == obj["rev"], "更新競合")
        obj["rev"] += 1
        record = dict(protocol=1, at=time.time_ns(), actor=actor, role=role, action=action,
                      decision=decision, previous=prev, value=obj)
        raw = encode(record)
        self.db.execute("INSERT INTO log(id,rev,prev,digest,entry) VALUES(?,?,?,?,?)",
                        (obj["id"], obj["rev"], prev, digest(raw), raw))

    def history(self, ident):
        records = self.db.execute("SELECT entry FROM log WHERE id=? ORDER BY rev", (ident,))
        return [{k: v for k, v in decode(raw).items() if k != "value"} for raw, in records]


def confirm(item, body):
    require(type(body.get("rev")) is int and item["rev"] == body["rev"]
            and version(item) == body.get("pin"), "対象が更新されました。最新版を確認してください。")
    return dict(revision=item["rev"], target=version(item))
