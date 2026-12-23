"""Post-shipment comparison for E14. No access to controller modules or private rows."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile, ZipInfo, ZIP_STORED

PUBLIC = Path(__file__).resolve().parent / "examples/e14"
REQUESTS = "43fedb380e83c4e997b2cd5475aca1b70c115902b6d9a382ad28fd57951ff75a"
INPUTS = {
    "course": "4b19b79927d42d5099e5991fb557accab3e441dd963cc136be6c52ee6a401357",
    "charge": "828731854e2817d75841bbb442c69bf0a69f9514b8609659de06cc6f2586e9e9",
    "water": "f4d970ce538c7b67e15a648464a8ee5605893ae72b7f176b23a091c68601b398",
    "build": "e63184f7f221ed0062ee3a326310031fc485317fcca3a6296e61927af850ecb2",
}
EXPECTED = {
    "course": "88293b59024d1426522717491ed46035599d3d6aeff800ed08f112510e66d794",
    "charge": "707c52299010cb225110edaea7d7c51996c1290593e4f5408c14ad01f41ded87",
    "water": "81abe96d2ab42a789a195e7a13533de1c43d4cb8152fc0d79592c1a9a98a285e",
    "build": "194467f9221d98a05d76ad25c8ebcdcc9d8f8a42cfbccda57fd18a7fccc38594",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def pinned(path, fingerprint):
    require(not path.is_symlink() and path.is_file() and path.stat().st_size <= 200_000,
            "source unavailable")
    data = path.read_bytes()
    require(sha256(data).hexdigest() == fingerprint, "changed source")
    return data


def orders():
    data = json.loads(pinned(PUBLIC / "orders.json", REQUESTS))
    require(list(data) == list(INPUTS) == list(EXPECTED), "order set")
    return data


ORDERS = orders()


def check(name: str, attachment: Path, request: str, delivery: bytes) -> bool:
    """Accept only the fixed request, source bytes and the complete canonical shipment."""
    frozen = orders()
    require(type(name) is str and name in frozen and type(request) is str
            and request == frozen[name], "unknown or changed order")
    pinned(attachment, INPUTS[name])
    require(type(delivery) is bytes and 0 < len(delivery) <= 501_000, "delivery size")
    try:
        with ZipFile(BytesIO(delivery)) as archive:
            entries = archive.infolist()
            require(len(entries) == 1, "inventory")
            entry = entries[0]
            require(entry.orig_filename == "metrics.csv" and entry.compress_type == ZIP_STORED
                    and entry.flag_bits == 0 and 0 < entry.file_size == entry.compress_size <= 500_000,
                    "unexpected member")
            data = archive.read(entry)
    except (BadZipFile, EOFError, RuntimeError, NotImplementedError) as exc:
        raise ValueError("unreadable delivery") from exc
    require(sha256(data).hexdigest() == EXPECTED[name], "incorrect table")
    # Reject trailing bytes, wrappers, links and non-contract metadata as well.
    buf = BytesIO()
    with ZipFile(buf, "w") as clean:
        clean.writestr(ZipInfo("metrics.csv"), data)
    require(buf.getvalue() == delivery, "noncanonical ZIP")
    return True
