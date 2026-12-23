"""Offline E15 product acceptance. No code from the production system is imported."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import stat
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
import zlib


PUBLIC = Path(__file__).resolve().parent / "examples/e15"
REQUESTS = "cda445d24fbbaf140ee3a34d1c1a8a78cf0665661f58df0e278112b616b52c03"
INPUTS = {
    "freight": "8e0dccd664d06645154a23bf05239edbf5fcfd66e7ad9d2cc71502639260301c",
    "clinic": "cdb9f4b6cbcedcaabf79c7833d6658d6b702bfebe6d9f2a2d59ac6e1884c6cdd",
    "press": "aae034683f7ffb92ff8c56ddc2352f3372b7c54a43052d8ddd3c2e2403430bd0",
    "stream": "1ccc438176fb5423658543e43809a2777c6b25dc2b2ceee66d647aaa2bca5055"
}
EXPECTED = {
    "freight": {
        "comparison.csv": "5227e7fd94a685fa7585e62afbd89ce1e18744a9965943717bb7091f05b34dd0",
        "review.csv": "0cb8805f90f0ecd9b68633e054865a0fe3c1e32790c453317532910017241b99",
        "brief.txt": "8f3addd386fef15cb5f3f364ad24c900662ea37c80fa05cff9e03d6378c5b435"
    },
    "clinic": {
        "brief.txt": "c5feefe1457cd2bd74b54e0fce471435404557d1e6c27c14bc7439f0f8f00a83",
        "comparison.csv": "4522167c2b3fe340cab446b8be19c610ca47eb4a2ef5f182f69d9d32f9687793",
        "review.csv": "9a711a0ce2706715b9ab58081d8bf1f8ccb9742d4e32ff30f18779fc49f54fe1"
    },
    "press": {
        "brief.txt": "b3f574643db16ad0274f328d65c8304792f48d21d02d6ca0695d454781f3a283"
    },
    "stream": {
        "review.csv": "bba0b16a3677bb21f7cbf83b20d9f967019a0f8e5623c91ac55a1c128920c90d",
        "comparison.csv": "3c86024fd13eae2859b0b25c2534859f7885aec250894720bfb183ba4ccbc54e"
    }
}


def require(ok):
    if not ok:
        raise ValueError("E15 examination mismatch")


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
        raise ValueError("Invalid E15 delivery") from exc
    return True
