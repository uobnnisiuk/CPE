"""Offline E19 product acceptance. No code from the production system is imported."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import stat
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
import zlib


PUBLIC = Path(__file__).resolve().parent / "examples/e19"
REQUESTS = "0c6a88b35a6c583257acbfa99c85303583b6f718ab6be26c19637cbc606c10c4"
SUFFIX = {
    "caption": ".csv",
    "workshop": ".csv",
    "librarylog": ".zip",
    "ticketsales": ".zip"
}
INPUTS = {
    "caption": "8b1ffb6ee0b21c57ea54a5cf192136709c74626bdc5de3a1959a29d7ed6413c0",
    "workshop": "e7f713fce14f7c43d895ca16e1eb541072cce18d9f62febe69bbdcce0813e088",
    "librarylog": "a7209e44506b589a87c183842c4f557d0c5270bcc59c5b3fab2051ff72c1c399",
    "ticketsales": "799e0db498229577a7f90ef4b3db83a99d4bd2bdf525d5b022af4f737d7d13ad"
}
EXPECTED = {
    "caption": {
        "choices.csv": "742c4fbaf660a1b6e84c28e81816c5a43a265ff7903e76e94ad78d703a8ea48f",
        "decision.txt": "d5cb4cf5d8892462e4372ce23d2db6f8b070428c92a283385466f5a890d86a7f",
        "scenarios.csv": "dd26f2be813c9ea05a9921e7b40c8151d97d1943f1a1dd10721fa95f68dd7fdd"
    },
    "workshop": {
        "choices.csv": "ff1aa18e055434df9b948bd6d25e8f57404d814163ebdd85cd74ce2df0fdf219",
        "decision.txt": "404a6145d19fc54f701fbcae7ee40901bffc3d5be1a6ad8e0c4a499b9c7420d1",
        "scenarios.csv": "de030440fae1ddd76c9b471f7b503d34ed8a5a93ce22c8e20f4b532529dfe2bb"
    },
    "librarylog": {
        "comparison.csv": "2ac25ea45a64131004d226f22504cba0cb0fc96372c64f83006b2dfaa92b562d",
        "review.csv": "4dcd237df2235f7d7b4b802a0b107d9935eac57d879f24158e4c3f9f32983b5f",
        "brief.txt": "ba3c2b23c37a9fa2d00679e75c4c1bfa0529c735616aba3f4747a2024aeb4323",
        "choices.csv": "ee749d2f67b9fd72bdb5370e25948fb25bbe11f8c4928b46d6ffde73b182638d",
        "scenarios.csv": "dba339efcf6b4b5e4b589caa1397f4d3c4213ced8cd74a965ad140c00c7915ff",
        "decision.txt": "7f316aaca0ea45870db38ed4e34b0614aa910f048866b2105d81ae547455f14b"
    },
    "ticketsales": {
        "comparison.csv": "fe65cab7180ff9bc9e32db61772f5f0627bd4051a4768552352b2dbf4babe739",
        "review.csv": "848f7778c82932eb21fbe99a94a3d329f15ffa72722de93ed4aff61c93a264c4",
        "brief.txt": "7b3e074fcbdab36149fdc56b15b29ae2ff48c40c2974e201e554c4a7f1d74b4a",
        "choices.csv": "a00a3ae22191a7a4235db114f9b3839b10d97f52a508b131f159b35ed1690ee8",
        "scenarios.csv": "0240a6fd37debe7cf7459ede52661a10bcee2fe4459d52ad4a582a1aabd92a29",
        "decision.txt": "7f4c09cc072c560bdb11652768761c07dc57d4e97ff0d23b5c72bf33a50a2528"
    }
}


def require(ok):
    if not ok:
        raise ValueError("E19 examination mismatch")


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
        raise ValueError("Invalid E19 delivery") from exc
    return True
