"""Pack the touhou_luna_nights folder into touhou_luna_nights.apworld. Run: python build.py"""
import json
import zipfile
from pathlib import Path

NAME = "touhou_luna_nights"
root = Path(__file__).resolve().parent
with zipfile.ZipFile(root / f"{NAME}.apworld", "w", zipfile.ZIP_DEFLATED) as z:
    for path in sorted((root / NAME).rglob("*")):
        if path.is_dir() or "__pycache__" in path.parts or "test" in path.parts:
            continue
        name = path.relative_to(root).as_posix()
        if path.name == "archipelago.json":
            manifest = json.loads(path.read_text(encoding="utf-8"))
            z.writestr(name, json.dumps({**manifest, "version": 7, "compatible_version": 7}))
        else:
            z.write(path, name)
print(f"Created {NAME}.apworld")
