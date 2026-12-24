"""Fixed policy, source pins, logical data ownership and an independent stop."""
from contextlib import contextmanager
from hashlib import sha256
import fcntl
import json
import os
from pathlib import Path
import re
import time
import uuid

HERE = Path(__file__).resolve().parent
TEAMS = ("control", "quality", "release")
MAX_CALLS, SECONDS, ATTEMPTS = 256, 30, 2
OWNERS = {
    "objective": "L4", "g1": "L3", "g2": "L3", "instance": "L2",
    "g3": "L1", "evidence": "QA", "gate": "QA", "validity": "L2",
    "permit": "Release", "summary": "L3", "decision": "L4",
    "proposal": "IMP", "review": "QA", "approval": "GOV", "effect": "L3",
}


class Halt(Exception):
    def __init__(self, reason, status="Blocked"):
        super().__init__(reason)
        self.status = status


def require(ok, why):
    if not ok:
        raise Halt(why)


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True,
                       allow_nan=False, indent=2) + "\n").encode()


def digest(data):
    return sha256(data).hexdigest()


def version(obj):
    return digest(encode(obj))


def decode(data):
    def unique(pairs):
        result = dict(pairs)
        require(len(pairs) == len(result), "duplicate key")
        return result
    return json.loads(data.decode(), object_pairs_hook=unique)


def read(path):
    require(path.is_file() and not path.is_symlink(), "invalid file")
    require(path.stat().st_size <= 2_000_000, "size limit")
    return path.read_bytes()


def sync_dir(path):
    fd = os.open(path, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def save_new(path, data):
    """Publish an immutable-by-contract file once. No overwrite even after crash."""
    tmp = path.with_name(".stage-" + uuid.uuid4().hex)
    with tmp.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream)
    require(read(tmp) == data, "write verification")
    os.link(tmp, path)
    tmp.unlink()
    sync_dir(path.parent)
    require(read(path) == data, "readback")


def safe_id(name):
    require(isinstance(name, str) and re.fullmatch(r"[a-z][a-z0-9-]{0,63}", name),
            "invalid id")
    return name


def folder(path):
    require(not path.is_symlink(), "symlink directory")
    path.mkdir(mode=0o700, exist_ok=True)
    return path


class Plant:
    """Trusted single-user directory. Process locks also serialize the stop latch."""
    def __init__(self, root=Path(".cpe")):
        self.root = folder(root)
        self.runs = folder(root / "runs")
        self.stop_file = root / "STOP"

    @contextmanager
    def lock(self, name, wait=True):
        fd = os.open(self.root / name, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
            except BlockingIOError:
                raise Halt("worker busy")
            yield
        finally:
            os.close(fd)

    def check(self):
        require(not os.path.lexists(self.stop_file), "GOV stop")

    def request_stop(self):
        """Publish the latch without waiting for an occupied worker to drain."""
        with self.lock("boundary"):
            if not os.path.lexists(self.stop_file):
                save_new(self.stop_file, b"Stop requested\n")

    def stop(self):
        self.request_stop()
        with self.lock("worker"):
            self.confirm()

    def confirm(self):
        require(self.stop_file.is_file(), "stop not latched")

    def resume(self):
        with self.lock("worker", False), self.lock("boundary"):
            self.confirm()
            self.stop_file.unlink()
            sync_dir(self.root)

    def lookup(self, name):
        path = self.runs / safe_id(name)
        require(path.is_dir() and not path.is_symlink(), "unknown run")
        return path


class Pins:
    def __init__(self, order, gold):
        self.paths = {"order": order, "gold": gold, "model": HERE / "training.json",
                      "inspector": HERE / "inspector.py"}
        self.raw = {k: read(p) for k, p in self.paths.items()}
        self.hashes = {k: digest(v) for k, v in self.raw.items()}

    def check(self):
        for k, p in self.paths.items():
            require(read(p) == self.raw[k], "stale " + k)


class Ledger:
    """Role-scoped append API. The filesystem and the controller code are trusted."""
    def __init__(self, plant, name):
        self.plant = plant
        self.name = safe_id(name)
        self.path = plant.runs / name
        self.path.mkdir(mode=0o700)
        sync_dir(plant.runs)
        self.objects = {}
        self.seq = 0

    def send(self, channel, sender, to, event, **details):
        self.seq += 1
        record = dict(run=self.name, seq=self.seq, channel=channel, sender=sender,
                      to=to, event=event, details=details)
        path = self.path / "events.jsonl"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "a") as stream:
            stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")

    def put(self, writer, kind, obj):
        require(OWNERS.get(kind) == writer and kind in OWNERS, "wrong owner")
        data = encode(obj)
        save_new(self.path / (kind + ".json"), data)
        self.objects[kind] = digest(data)
        self.send("data", writer, "DB", kind, sha256=digest(data))
        return digest(data)

    def verify(self):
        for k, expected in self.objects.items():
            require(digest(read(self.path / (k + ".json"))) == expected, "changed " + k)

    def seal(self):
        files = {p.name: digest(read(p)) for p in self.path.iterdir()
                 if p.is_file() and not p.name.startswith(".")}
        save_new(self.path / "manifest.json", encode(files))


def audit(path):
    manifest = decode(read(path / "manifest.json"))
    require(isinstance(manifest, dict) and {"events.jsonl", "summary.json", "decision.json"}
            <= manifest.keys(), "incomplete run")
    require(set(manifest) == {p.name for p in path.iterdir() if p.name != "manifest.json"},
            "unexpected contents")
    for name, expected in manifest.items():
        require(digest(read(path / name)) == expected, "mismatch " + name)
    return manifest


class Guard:
    def __init__(self, ledger, pins):
        self.db = ledger
        self.pins = pins
        self.deadline = time.monotonic() + SECONDS
        self.calls = 0

    def check(self):
        self.db.plant.check()
        require(time.monotonic() < self.deadline, "deadline")
        self.pins.check()

    @contextmanager
    def commit(self, actor, action):
        with self.db.plant.lock("boundary"):
            self.check()
            self.db.verify()
            self.db.send("governance", "GOV", actor, "authorized", action=action)
            yield

    def charge(self, actor, op):
        with self.db.plant.lock("boundary"):
            self._reserve(actor, op)

    def _reserve(self, actor, op):
        self.check()
        if self.calls >= MAX_CALLS:
            raise Halt("call limit", "Exhausted")
        self.calls += 1
        self.db.send("resource", actor, "XRI", op, call=self.calls)
