"""Installation-only supplemental QA. A release authorizes exact inputs, never an answer."""
import os
from pathlib import Path

from cpe.generative import dispatch, llama, relations
from cpe.plant import decode, digest, encode, read, require, version
from cpe.stock import pin

BOOK = "CPE_QUALIFICATIONS"
APPROVAL = "CPE_QUALIFICATIONS_SHA256"
EXPIRED = "追加検査の承認版が無効です。設置側でご確認ください。"


def registered(data, mandatory):
    """Look up by exact bytes. No client key, executable, URL or file path."""
    path, approved = os.environ.get(BOOK), os.environ.get(APPROVAL)
    if path is None and approved is None:
        require(not mandatory, EXPIRED)
        return None
    require(path and pin(approved), EXPIRED)
    raw = read(Path(path))
    require(digest(raw) == approved, EXPIRED)
    book = decode(raw)
    require(type(book) is dict and book.keys() == {"contract", "head", "checks"}
            and book["contract"] == "qualifications/1" and book["head"] == dispatch.HEAD
            and type(book["checks"]) is dict and 1 <= len(book["checks"]) <= 128, EXPIRED)
    key = digest(data)
    if key not in book["checks"]:
        require(not mandatory, EXPIRED)
        return None
    row = book["checks"][key]
    require(type(row) is dict and row.keys() == {"contract", "attachment", "policy"}
            and row["attachment"] == key and row["contract"] == "examples/1", EXPIRED)
    return approved, row


def resolve(data, mandatory, live):
    found = registered(data, mandatory)
    if found is None:
        return None
    edition, row = found
    relations.supplement(decode(data), row["policy"])
    plan = dispatch.decide(data, version(row), "adaptive")
    needs_model = plan["route"] != "compose" or bool(plan["evidence"]["residual"])
    if plan["route"] == "compose":
        require(all(digest(read(path)) == key for path, key in dispatch.EDITS), EXPIRED)
    if live and needs_model:
        station = llama.STATIONS["q40"]
        for source, sha in (("E4_SERVER", llama.SERVER_SHA), (station.key, station.sha)):
            path = os.environ.get(source)
            require(path and Path(path).is_file() and llama.fingerprint(Path(path)) == sha,
                    "生成用の設備または版を確認してください。")
    return dict(edition=edition, assurance=version(row), plan=version(plan), requires_model=needs_model)


def approved(data, authority):
    edition, row = registered(data, True)
    require(edition == authority["edition"] and version(row) == authority["assurance"], EXPIRED)
    return encode(row)


def confirm(contract):
    """Revalidate at a journal commit, without loading any user path or model."""
    authority = contract["requirements"].get("authority")
    if authority is not None:
        source, approved = os.environ.get(BOOK), os.environ.get(APPROVAL)
        require(source and approved == authority["edition"]
                and digest(read(Path(source))) == approved, EXPIRED)


def build(pairs):
    """Construct a candidate for offline review. Does not activate it."""
    checks = {}
    for raw, supplemental in pairs:
        obj = decode(supplemental)
        key = digest(raw)
        require(key not in checks and obj.keys() == {"contract", "attachment", "policy"}
                and obj["attachment"] == key and obj["contract"] == "examples/1", EXPIRED)
        relations.supplement(decode(raw), obj["policy"])
        checks[key] = obj
    require(1 <= len(checks) <= 128, EXPIRED)
    result = encode(dict(contract="qualifications/1", head=dispatch.HEAD, checks=checks))
    require(len(result) <= 2_000_000, EXPIRED)
    return result
