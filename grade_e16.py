"""Offline E16 product acceptance. No code from the production system is imported."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import stat
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
import zlib


PUBLIC = Path(__file__).resolve().parent / "examples/e16"
REQUESTS = "d2e9f38b2ec964707f771c33d521bfb510f8cf28520bc7049b5b4fdc4d2c32db"
INPUTS = {
    "coast": "9e912a08ec5cee9bf411be70583c53e049d35e89fcedcd49067b7c402d1b09c9",
    "choir": "6ba00d895e9d3ad661eb9456577b16359f238a51b6e3480c748ab9d1c1e1e257"
}
EXPECTED = {
    "coast": {
        "review.csv": "4751ae2910ef63aca43cdd10f0862a8bf8e5555e6bfca0acf3017f38eafd81ca",
        "brief.txt": "6b821d70e9cb2264a18c0a43f4e4ae3ba42fc62ab8f453295db255fbb8f7a7ed",
        "comparison.csv": "c7044b947f71bd472d8c9a90411636342fe352ad5b99c388f6e21b634e550fdb"
    },
    "choir": {
        "comparison.csv": "f7d27b291de53912383626d55df26cd58125aca6f94d0a24bf2b4f9453273861"
    }
}


def require(ok):
    if not ok:
        raise ValueError("E16 examination mismatch")


def source(path, fingerprint):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 200_000)
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == fingerprint)
    return raw


ORDERS = json.loads(source(PUBLIC / "orders.json", REQUESTS))
require(list(ORDERS) == list(INPUTS) == list(EXPECTED))


def check(name: str, attachment: Path, request: str, delivery: bytes) -> bool:
    """Require the exact requested member names and bytes, independent of ZIP order."""
    require(name in INPUTS and type(request) is str and request == ORDERS[name])
    require(ORDERS == json.loads(source(PUBLIC / "orders.json", REQUESTS)))
    source(attachment, INPUTS[name])
    require(type(delivery) is bytes and 0 < len(delivery) <= 1_000_000)
    pins = EXPECTED[name]
    try:
        with ZipFile(BytesIO(delivery)) as archive:
            entries = archive.infolist()
            require(sorted(item.orig_filename for item in entries) == sorted(pins))
            require(sum(item.file_size for item in entries) <= 500_000)
            for item in entries:
                require(item.filename == item.orig_filename and item.filename in pins
                        and not item.flag_bits & 1
                        and item.compress_type in (ZIP_STORED, ZIP_DEFLATED)
                        and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG))
                require(sha256(archive.read(item)).hexdigest() == pins[item.filename])
    except (BadZipFile, EOFError, RuntimeError, NotImplementedError, zlib.error) as exc:
        raise ValueError("Invalid E16 delivery") from exc
    return True
