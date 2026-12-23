"""Shared attachment limits and unambiguous, fail-closed capability routing."""
import io
import re
import stat
import zipfile
import zlib

from ..plant import Halt, require
from .catalog import FAMILIES

def unpack(blob, filename):
    """Read to memory only. Neither paths nor file contents are commands."""
    extensions = set().union(*(family.SUFFIXES for family in FAMILIES.values()))
    suffix = filename.rpartition(".")[2].lower()
    if suffix in extensions:
        require(len(blob) <= 200_000, "oversized attachment")
        raw = {"source." + suffix: blob}
    else:
        raw = {}
        try:
            with zipfile.ZipFile(io.BytesIO(blob)) as archive:
                entries = archive.infolist()
                require(1 <= len(entries) <= 8, "member count")
                require(sum(e.file_size for e in entries) <= 200_000, "expanded size")
                for e in entries:
                    name = e.filename
                    require(name == e.orig_filename and len(name) <= 100
                            and re.fullmatch(r"[\w-][\w .-]*\.\w+", name, re.I)
                            and name.rpartition(".")[2].lower() in extensions
                            and name.casefold() not in {n.casefold() for n in raw},
                            "unsafe, duplicate or unsupported ZIP member")
                    require(not e.flag_bits & 1 and not stat.S_ISLNK(e.external_attr >> 16)
                            and e.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                            "unsupported ZIP member")
                    raw[name] = archive.read(e)
        except (zipfile.BadZipFile, RuntimeError, EOFError, zlib.error, ValueError) as exc:
            raise Halt("invalid ZIP") from exc
    try:
        texts = {name: data.decode("utf-8-sig") for name, data in raw.items()}
    except UnicodeError as exc:
        raise Halt("expected UTF-8") from exc
    require(all("\x00" not in s and s.strip() for s in texts.values()), "empty or binary")
    return texts


def resolve(request, files):
    require(type(request) is str and 0 < len(request) <= 500, "invalid request")
    candidates = []
    for kind, family in FAMILIES.items():
        proposal = family.recognize(request, files)
        if proposal is not None:
            require(proposal["kind"] == kind, "wrong profile")
            candidates.append(proposal)
    require(len(candidates) == 1, "ambiguous or unsupported request and sources")
    result, = candidates
    products = result["products"]
    require(products and sorted(set(products)) == products and
            all(re.fullmatch(r"[\w-]+\.[a-z0-9]+", p) for p in products), "delivery names")
    # The optional preamble can also be a literal first grouping column.
    # Apply before dispatch, including the legacy single-sum matcher.
    if (re.sub(r"\s", "", request).startswith("添付CSVから、")
            and (len(result.get("groups", ())) == 1 or "group" in result)):
        from .profiles.tabular import columns
        require(all("添付CSVから" not in columns(data) for data in files.values()),
                "ambiguous first group and preamble")
    return result
