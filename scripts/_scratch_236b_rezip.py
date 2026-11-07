"""Repack the ac922 bundle with POSIX entry names (Compress-Archive writes '\')."""
import zipfile
from pathlib import Path

SRC = Path(r"C:\Users\MR\.sclaw\workspace\outputs\probe_bundle")
DST = Path(r"C:\Users\MR\.sclaw\workspace\outputs\probe_bundle_posix.zip")

with zipfile.ZipFile(DST, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(SRC.rglob("*")):
        if p.is_file():
            z.write(p, p.relative_to(SRC).as_posix())
print("wrote", DST, DST.stat().st_size, "bytes")
with zipfile.ZipFile(DST) as z:
    print("\n".join(z.namelist()[:5]), "\n... total", len(z.namelist()))
