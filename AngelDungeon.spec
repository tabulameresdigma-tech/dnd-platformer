# -*- mode: python ; coding: utf-8 -*-
from pathlib import PurePosixPath
from PyInstaller.utils.hooks import collect_all

datas = [("assets", "assets")]
binaries = []
hiddenimports = [
    "src.controls",
    "src.views.controls_view",
    "src.entities.relics",
    "src.entities.enemies",
    "src.entities.enemies.archetypes",
    "src.entities.enemies.echoes",
    "src.entities.minibosses",
    "src.entities.minibosses.catalog",
    "src.entities.bosses",
    "src.entities.bosses.base",
    "src.entities.bosses.umbrael",
    "src.entities.bosses.cineris",
    "src.entities.bosses.aion",
    "src.entities.bosses.nomos",
    "src.entities.bosses.nihil",
    "src.entities.bosses.aporia",
    "src.entities.bosses.tabula",
    "src.dungeon.plaque",
    "src.dungeon.mnemosiel",
    "src.dungeon.labyrinth",
]

for pkg in ("arcade", "pyglet", "pymunk", "pytiled_parser", "PIL"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)


def _normalize_dest(dest: str) -> str:
    return PurePosixPath(dest.replace("\\", "/")).as_posix()


def _clean_toc(toc):
    """Elimina el entry roto arcade/VERSION/VERSION del hook de Arcade y deduplica rutas."""
    cleaned = []
    seen = set()
    for entry in toc:
        dest = _normalize_dest(entry[0])
        dest_lower = dest.lower()
        # Bug conocido en arcade/__pyinstaller/hook-arcade.py:
        # agrega (arcade/VERSION, "./arcade/VERSION"), creando arcade/VERSION/VERSION
        # que colisiona con el archivo arcade/VERSION al extraer en modo --onefile.
        if dest_lower == "arcade/version/version" or dest_lower.startswith("arcade/version/"):
            continue
        if dest_lower in seen:
            continue
        seen.add(dest_lower)
        cleaned.append(entry)
    return cleaned


a.datas = _clean_toc(a.datas)
a.binaries = _clean_toc(a.binaries)

# Verificación en tiempo de compilación: garantiza cero colisiones archivo vs carpeta.
_all_paths = {
    _normalize_dest(entry[0]).lower()
    for entry in (list(a.datas) + list(a.binaries))
}
_all_dirs = set()
for _p in _all_paths:
    _parts = PurePosixPath(_p).parts
    for _i in range(1, len(_parts)):
        _all_dirs.add("/".join(_parts[:_i]))
_collisions = sorted(_all_paths & _all_dirs)
if _collisions:
    raise RuntimeError(f"Colisión archivo/carpeta en TOC de PyInstaller: {_collisions}")
if "arcade/version" not in _all_paths:
    raise RuntimeError("Falta el archivo 'arcade/VERSION' en a.datas.")

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="AngelDungeon",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)
