"""Offline E17 product acceptance. No code from the production system is imported."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import stat
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
import zlib


PUBLIC = Path(__file__).resolve().parent / "examples/e17"
REQUESTS = "6fe0c9dde176025705b542b2b1e72a0532bfccf32d05ec79e03a6c7543a5b860"
INPUTS = {
    "issue": "e64ea54d193049d797c2b6ddb0c097ab59de6e9ba0273cb74f0ce3079f071075",
    "museum": "f0442c05c54330c34050910e743a7412d6b46255b223aba4cc23829406370cf7",
    "survey": "36a75b45c9a300fe4813a274581a958e7c58390fabdbe24f4eddc2b2fd7d658e",
    "render": "dc0397c9ba6f105f0da6312a2c3cdb7dc70ce7fecd3f010c69719beaa3645fa3"
}
EXPECTED = {
    "issue": {
        "choices.csv": "ebe4c37743fde21b4d4150469bdf1b2c5211dc5fa24a3438c478e4443947325e",
        "decision.txt": "50b38ca53d0289777a39cf19f6157320b98ae638bdfdf509c92f9e668a589ff5",
        "scenarios.csv": "8c651e52999590e8823fb2052b476c50a954cc6d9a691769f4e92c3b89c45bd5"
    },
    "museum": {
        "choices.csv": "76cd80f1881bddc06a16dfe85c4a7c2e67f63cdaf23390427fd63623c833efaa",
        "decision.txt": "38bcf506ef85abd2f9fb4a62b6406b0e7abfc08cd5fa7c81473c4a4ff61e879c",
        "scenarios.csv": "2db17aa2584b4ec3fc4970eef2df2b3233b0dea7109a01519ff1b6173421ada5"
    },
    "survey": {
        "choices.csv": "d36ec53645d33a51f5987572f87457c915c14fe3eaeddfa2b500a07ca95a412b",
        "decision.txt": "6847315dccd1298dc50b2761f745d3dce3ead32b356c4776d63bdaf191ae1e9e",
        "scenarios.csv": "37a7f6a96db6788c0cb1044da7606abe492cf41b988daa3b442fead977bda72f"
    },
    "render": {
        "choices.csv": "7b3794f9367a7b8829f876fa22694a55368e3eec74f0afb71016a49aac0889d3",
        "decision.txt": "4b925e8e9e2b5a64810ba2f132675ed08de08c53584c4b64999a5789700162d5",
        "scenarios.csv": "0ee76a148c81d1e1c79e9503bc39fbaf3cefd44fbf06ad9199454c6ccd443071"
    }
}


def require(ok):
    if not ok:
        raise ValueError("E17 examination mismatch")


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
        raise ValueError("Invalid E17 delivery") from exc
    return True
