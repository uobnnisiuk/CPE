"""Versioned production recipes. No executable payloads or previous permits."""
import os
import re
import uuid

from .plant import HERE, decode, digest, encode, folder, read, require, save_new, sync_dir, version
from .generative import dataflow

SCOPE = "series-int[-1000,1000]/0..32->int;5+12/v1"
PORT = dict(args=["series"], name="projection", tests=[])


def abi():
    # A change to semantics or the independent worker requires requalification.
    return version({k: digest(read(HERE/"generative"/(k+".py")))
                    for k in ("dataflow", "worker", "clarify", "hypotheses", "relations")})


def portable(api, text):
    """Do not rename by string substitution in untrusted source."""
    require(len(api["args"]) == 1, "recipe signature")
    graph = dataflow.projection(api, text)
    names = {api["args"][0]: "series", "0": "0"}
    for key in graph["schedule"]:
        node = graph["nodes"][key]
        require(all(k in names for k in node["args"]) and
                not (node["op"] == "abs" and node["types"] == "s"), "unsupported transfer")
        names[key] = node["op"] + "(" + ",".join(names[k] for k in node["args"]) + ")"
    term = names[graph["outputs"]["projection"]]
    dataflow.projection(PORT, term)
    return term


def identity(term):
    return version(dict(scope=SCOPE, term=term))


def pin(value):
    return type(value) is str and re.fullmatch("[a-f0-9]{64}", value)


def validate(book):
    require(type(book) is dict and book.keys() == {
        "contract", "scope", "abi", "epoch", "parent", "entries", "withdrawn", "review"
    } and book["contract"] == "recipes/1" and book["scope"] == SCOPE and book["abi"] == abi()
            and type(book["epoch"]) is int and book["epoch"] >= 1
            and (book["parent"] is None if book["epoch"] == 1 else pin(book["parent"]))
            and pin(book["review"]), "recipe edition")
    entries, dead = book["entries"], book["withdrawn"]
    require(type(entries) is dict and 1 <= len(entries) <= 32 and type(dead) is dict
            and dead.keys() <= entries.keys() and all(pin(v) for v in dead.values()), "inventory")
    for key, item in entries.items():
        require(item.keys() == {"term", "origin", "evidence", "parents", "epoch"}
                and identity(item["term"]) == key and portable(PORT, item["term"]) == item["term"]
                and pin(item["origin"]) and pin(item["evidence"])
                and type(item["epoch"]) is int and 0 < item["epoch"] <= book["epoch"]
                and type(item["parents"]) is list and item["parents"] == sorted(set(item["parents"]))
                and all(p in entries and entries[p]["epoch"] < item["epoch"]
                        and (key in dead or p not in dead) for p in item["parents"]), "invalid recipe")
    return book


def edition(parent, additions, review, withdraw=()):
    entries, dead = {}, {}
    if parent is not None:
        validate(parent)
        entries.update(parent["entries"])
        dead.update(parent["withdrawn"])
    require(bool(additions) != bool(withdraw) and not entries.keys() & additions.keys()
            and set(withdraw) <= entries.keys()-dead.keys(), "invalid amendment")
    entries.update(additions)
    dead.update(dict.fromkeys(withdraw, review))
    for key in sorted(entries, key=lambda k: entries[k]["epoch"]):
        if set(entries[key]["parents"]) & dead.keys():
            dead.setdefault(key, review)
    return validate(dict(contract="recipes/1", scope=SCOPE, abi=abi(),
                         epoch=1 if parent is None else parent["epoch"]+1,
                         parent=None if parent is None else version(parent), entries=entries,
                         withdrawn=dead, review=review))


def current(plant, expected=None):
    """Under the plant boundary lock, require one intact chain ending at the head.

    A torn activation or partial restore is not a fresh installation. Stop for
    operator reconciliation rather than implicitly rolling back a withdrawal.
    """
    history, target = folder(plant.root/"editions"), plant.root/"stock.json"
    remaining = {src.name for src in history.iterdir()}
    if not os.path.lexists(target):
        require(not remaining and expected is None, "missing active edition")
        return None
    raw = read(target)
    require(expected is None or digest(raw) == expected, "stale stock")
    head = validate(decode(raw))
    require(len(remaining) == head["epoch"], "edition history gap")
    key = digest(raw)
    for index in range(len(remaining), 0, -1):
        require(key in remaining, "invalid edition ancestry")
        remaining.remove(key)
        data = read(history/key)
        require(digest(data) == key, "damaged edition")
        edition = decode(data)
        require(edition["epoch"] == index, "broken chain")
        key = edition["parent"]
    require(key is None, "missing genesis")
    return head


def install(plant, candidate, approved):
    """Trusted installation only. Compare-and-swap under the same lock as dispatch."""
    raw = read(candidate)
    require(digest(raw) == approved, "unapproved edition")
    book = validate(decode(raw))
    require(encode(book) == raw, "noncanonical edition")
    target = plant.root/"stock.json"
    with plant.lock("boundary"):
        plant.check()
        previous = current(plant)
        old = previous["entries"] if previous else {}
        revoked = previous["withdrawn"] if previous else {}
        new = {k: v for k, v in book["entries"].items() if k not in old}
        require(all(item["epoch"] == book["epoch"] for item in new.values())
                and edition(previous, new, book["review"], book["withdrawn"].keys()-revoked.keys())
                == book, "stale or rewritten edition")
        archive = folder(plant.root/"editions")/approved
        if not archive.exists():
            save_new(archive, raw)
        require(read(archive) == raw, "edition collision")
        temp = target.with_name(".activation-"+uuid.uuid4().hex)
        save_new(temp, raw)
        os.replace(temp, target)
        sync_dir(target.parent)
        require(read(target) == raw, "activation readback")
    return approved
