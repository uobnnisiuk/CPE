"""Offline E18b product acceptance. No code from the production system is imported."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import stat
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
import zlib


PUBLIC = Path(__file__).resolve().parent / "examples/e18/checks"
REQUESTS = "fde22ad0f1b437418d95dd30ef42115dea7115c94516b0852d0d16c242e9c6d8"
INPUTS = {
    "ink": "376e30aefd4538710a863642132a4f45bbd1f096b01ba1d9726947c10f384911",
    "renderfarm": "f17cbef1ba98c6b5220af045df5d7d6b5ed85076909b658766fb451250887e95"
}
EXPECTED = {
    "ink": {
        "comparison.csv": "2aa73698c7788e91ac32329ec655d014dac87ae8207b6bc04f20fa2931d42def",
        "review.csv": "283fdc79f09e0a9f235a0fd313ab468b19008e90ea11990c9677dcdb6c19f342",
        "brief.txt": "cfb3e0e7d1d0594ce3edfa24092b82002f1ad32fd6378eed974a12175be64d5d",
        "choices.csv": "68d6b108b1ac85d8b800b22d4f182eb3e05eb6276f6693cc27721a0fb676e1d3",
        "scenarios.csv": "0880237c863fc49f87a150092f813b15ffdee75c5957b327052c0a40fe600407",
        "decision.txt": "d00081d68d73e963ad3270db3de1c6172b0619b9556e1699c1f78b9c918870cb"
    },
    "renderfarm": {
        "comparison.csv": "b6cbe900dd66cab80e0bc418613f59448719b59930646dd669502df74f1a743b",
        "review.csv": "91a7e4398477889f46b704aef78d33a4a8af6df773b14d823043d3e36c77d851",
        "brief.txt": "bea10fb8b0d6c6370ef4259b53985ce0b6e54de6d67bac628bb30fa08c550e1d",
        "choices.csv": "f0c6394940f0863e73c6005dbc93d8180329b65c2c2c18c75e0231c44a3fdfbc",
        "scenarios.csv": "b99bb1a4fc2e5b0fca232bd1198504cc5554ce2ea2098696534c14b77b886569",
        "decision.txt": "ea3c67eaa6e6afe06dfc32ee85bcb00f76f4335c9afebd6fc28287b30a388d15"
    }
}


def require(ok):
    if not ok:
        raise ValueError("E18b examination mismatch")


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
        raise ValueError("Invalid E18b delivery") from exc
    return True
