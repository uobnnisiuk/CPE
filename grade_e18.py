"""Offline E18 product acceptance. No code from the production system is imported."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import stat
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
import zlib


PUBLIC = Path(__file__).resolve().parent / "examples/e18"
REQUESTS = "feffc038f3d868964c302c4243a113c03203470bc18345aa9adeddd2c8ada5b4"
INPUTS = {
    "scans": "e1a2095d2513fa773defae420a3e9f9ff0a2e2ca061645cd4384c7ae40c55c4e",
    "flora": "e6fd24e9d1331d0b7815030fd202e16260dda941b545e861475d5f727809fec9",
    "builds": "2fc3d95395a1ae851ae545c883e340529c962aac6dbc875129d9377533a756e1",
    "transitlog": "f59e142ab3674fe9069837a45b3692e7f123e20762db8f6c759827152fed4577"
}
EXPECTED = {
    "scans": {
        "comparison.csv": "20df46e0e5acdb33dfca8f48401378c13e39b4729162077196c18325e9efb6d6",
        "review.csv": "bc2cf059f74e9e0b09a6f375ad74a86e212cdb5f258c53def99db07770a05bc3",
        "brief.txt": "050e3074861fdd6275a0f0d2df2cbcbbb0055266f7ae2dffe9224146bd5ae84c",
        "choices.csv": "c7d3e79573ac6c4b4d97bb3f2c9cd0ee8647c32e8de69dbc447ed89c95747a72",
        "scenarios.csv": "6bc26f98da3753e1b2e49bb6c2edc53f750017acfb53f4794f80b7a3725cf9a3",
        "decision.txt": "7e0273068b8025f417e7b225591cb01ba22af0ca9dc4f9eb76cdc35b39269336"
    },
    "flora": {
        "comparison.csv": "f9c7baadfac5fe0a693e6dcf209fd55dac0fadb67130c1079e9fe66a4043b5d0",
        "review.csv": "c19f3191bae12f2bfecf15d2b7cd9d3cecd51ab91c09dabbe621c45c6a4d47cf",
        "brief.txt": "b09032b84b5ff2988565423e711b934821e310207d3e877fc33a9d98abe2d504",
        "choices.csv": "d36ec53645d33a51f5987572f87457c915c14fe3eaeddfa2b500a07ca95a412b",
        "scenarios.csv": "21764e7de93bb268218fde89901de3d570850ddd50be0cdf972f381928cacd9f",
        "decision.txt": "d980eb067601837b6b11c4e5e2bf1caf33fbc7bf94a77e6f038a4b784f5107a5"
    },
    "builds": {
        "comparison.csv": "7a820a1ec95395d0ee810bba597800e7b31dd3e49c2df106bfd288f31e7b268b",
        "review.csv": "9b30292781921e8d831f16211eac6a5a3e29a0a6b246b0d7e07a8573e55cf5dc",
        "brief.txt": "b5a4664ceaaa06c2b214883224a11d9d715976c0366093c3c87925d84b48d14d",
        "choices.csv": "cb6f8067cfbe8aa8dde4273bdf96671fd4134e8a60dd7e591e426dbd44f6fc6e",
        "scenarios.csv": "7b59e6db77e26c87b517dfd6bf294fcfe44a462c1dca87992f5aaceddddf0209",
        "decision.txt": "ea1ba71274519598a1424b0cfd0c2c6d90cb53118674856baa5a4f86a33627af"
    },
    "transitlog": {
        "comparison.csv": "549af53316dfed667e4cd091c5bc57920f6e02f7e65c4741ac6a858c9751c779",
        "review.csv": "f179e1651e247b31a605ad1479d9e6605e1dbcb3a89a6cd169d3cfff67843745",
        "brief.txt": "88321cbcb8c123a3d8b47ccdf220540930d507bed8ebefbffe08a8ecb1043cc2",
        "choices.csv": "cb3a976d5716c8e4bd74755916b30104e1ca9a039de00fdb1a61bdef96bb9ab9",
        "scenarios.csv": "fe815cece8232d202d7561e1730c98c42cc9b6b47ac9cf5a83a4b724343ad713",
        "decision.txt": "4144acd2edba7a0b14d73a7c39b0fc0ff449f10636aa6370bc985a54489d6b4f"
    }
}


def require(ok):
    if not ok:
        raise ValueError("E18 examination mismatch")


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
        raise ValueError("Invalid E18 delivery") from exc
    return True
