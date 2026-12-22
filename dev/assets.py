"""Verify all local assets. Restore missing vendor files from pinned npm archives."""

import hashlib
import io
import tarfile
import urllib.request
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sources = {
    "Cairo.ttf": (
        "@expo-google-fonts/cairo",
        "0.4.2",
        "400Regular/Cairo_400Regular.ttf",
    ),
    "CairoBold.ttf": ("@expo-google-fonts/cairo", "0.4.2", "700Bold/Cairo_700Bold.ttf"),
    "chart.umd.min.js": ("chart.js", "4.6.3", "dist/chart.umd.min.js"),
    "lucide.min.js": ("lucide", "1.95.0", "dist/umd/lucide.min.js"),
    "inter-latin-wght-normal.woff2": (
        "@fontsource-variable/inter",
        "5.3.2",
        "files/inter-latin-wght-normal.woff2",
    ),
}
for line in (root / "assets.sha256").read_text().splitlines():
    hash_, name = line.split("  ")
    path = root / "static" / name
    if not path.exists() and name in sources:
        pkg, version, member = sources[name]
        url = f"https://registry.npmjs.org/{pkg}/-/{pkg.split('/')[-1]}-{version}.tgz"
        with urllib.request.urlopen(url, timeout=60) as resp:
            with tarfile.open(fileobj=io.BytesIO(resp.read()), mode="r:gz") as archive:
                data = archive.extractfile("package/" + member).read()
                if hashlib.sha256(data).hexdigest() != hash_:
                    raise SystemExit("Download integrity error")
                path.write_bytes(data)
    if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != hash_:
        raise SystemExit("Restore from original package: " + name)
print("Offline assets verified")
