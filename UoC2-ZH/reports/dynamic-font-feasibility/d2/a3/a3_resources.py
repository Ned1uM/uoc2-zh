"""Measure D2 font bytes alone, without writing an archive or estimating runtime costs."""
from io import BytesIO
import stat
from zipfile import ZIP_STORED, ZipFile, ZipInfo


PREFIX = "UoC2-ZH-Enhanced/assets/fonts/"
A2 = {"UoC2D2" + suffix + ".ttf" for suffix in (
    "Obj2-Bold", "Bonus2-Bold", "Desc1-Regular", "Turn2-Bold", "Score2-Bold", "Time2-Regular")}
A3 = {"UoC2D2" + suffix + ".ttf" for suffix in (
    "Obj3-Bold", "Bonus3-Bold", "Info3-Regular", "Score3-Bold")}


def _sizes(files, expected):
    # Exact basenames also reject nested paths, case aliases and unrelated assets.
    if files.keys() != expected or not all(isinstance(b, bytes) and b for b in files.values()):
        raise ValueError("Unexpected D2 filename inventory, empty font or non-byte payload")
    if len(set(files.values())) != len(files):
        raise ValueError("Duplicate D2 font contents")
    sizes = {name: len(files[name]) for name in sorted(files)}
    raw = sum(sizes.values())
    # Mirror stage2/d1_serif_package.make_zip for the enhanced package's font members.
    with BytesIO() as stream:
        with ZipFile(stream, "w", compression=ZIP_STORED) as archive:
            for name in sizes:
                entry = ZipInfo(PREFIX + name, date_time=(1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = (stat.S_IFREG | 0o644) << 16
                archive.writestr(entry, files[name])
            payload = sum(entry.compress_size for entry in archive.infolist())
        total = stream.tell()
    if payload != raw:
        raise ValueError("ZIP_STORED payload differs from source bytes")
    return dict(count=len(files), file_bytes=sizes, raw_bytes=raw, zip_payload_bytes=payload,
                zip_overhead_bytes=total-payload, zip_bytes=total)


def measure(old: dict[str, bytes], new: dict[str, bytes]) -> dict:
    """Compare the same font-only scope for A2 and A3. Percentages use A2 as denominator."""
    a2, a3 = _sizes(old, A2), _sizes(new, A3)
    saved = {key: a2[key]-a3[key] for key in ("count", "raw_bytes", "zip_bytes")}
    for kind in ("raw", "zip"):
        key = kind + "_bytes"
        saved[kind + "_percent"] = round(100 * saved[key] / a2[key], 2)
    return dict(method=dict(scope="D2 fonts only", prefix=PREFIX, compression="ZIP_STORED",
                            zip_bytes="payload plus local headers, central directory and end record"),
                a2=a2, a3=a3, saved=saved)
