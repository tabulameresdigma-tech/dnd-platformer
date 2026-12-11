"""Herramienta CLI para limpiar fondo (chroma/sólido), quitar halos y centrar sprites RGBA.

Uso:
  .venv/bin/python tools/prepare_assets.py clean <entrada> <salida.png> --size 64
  .venv/bin/python tools/prepare_assets.py optimize-tiles
"""

import argparse
from collections import deque
import math
import os
from PIL import Image


def remove_border_background(img: Image.Image, tolerance: int = 42, chroma: bool = False) -> Image.Image:
    """Elimina fondo sólido o chroma-key (verde/magenta) conectado a bordes y huecos interiores."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    pixels = rgba.load()

    corners = [
        pixels[0, 0],
        pixels[w - 1, 0],
        pixels[0, h - 1],
        pixels[w - 1, h - 1],
    ]
    if all(c[3] < 20 for c in corners):
        return rgba

    opaque_corners = [c for c in corners if c[3] >= 20]
    bg_r = sum(c[0] for c in opaque_corners) // len(opaque_corners)
    bg_g = sum(c[1] for c in opaque_corners) // len(opaque_corners)
    bg_b = sum(c[2] for c in opaque_corners) // len(opaque_corners)

    is_green_key = chroma and (bg_g > 170 and bg_r < 110 and bg_b < 110)
    is_magenta_key = chroma and (bg_r > 170 and bg_b > 170 and bg_g < 110)

    def is_bg(r: int, g: int, b: int, a: int) -> bool:
        if a < 20:
            return True
        if is_green_key:
            return (g - max(r, b)) > 55 and g > 120
        if is_magenta_key:
            return (min(r, b) - g) > 55 and r > 120 and b > 120
        return math.sqrt((r - bg_r) ** 2 + (g - bg_g) ** 2 + (b - bg_b) ** 2) <= tolerance * 1.4

    visited = [[False] * w for _ in range(h)]
    queue = deque()

    # Semillas en los bordes
    for x in range(w):
        for y in (0, h - 1):
            if not visited[y][x] and is_bg(*pixels[x, y]):
                visited[y][x] = True
                queue.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if not visited[y][x] and is_bg(*pixels[x, y]):
                visited[y][x] = True
                queue.append((x, y))

    # Si es chroma-key puro (verde o magenta), también sembrar huecos interiores (ej. entre piernas o bastón)
    if is_green_key or is_magenta_key:
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                if not visited[y][x]:
                    r, g, b, a = pixels[x, y]
                    if is_green_key and (g - max(r, b)) > 90 and g > 150:
                        visited[y][x] = True
                        queue.append((x, y))
                    elif is_magenta_key and (min(r, b) - g) > 90 and r > 150 and b > 150:
                        visited[y][x] = True
                        queue.append((x, y))

    while queue:
        cx, cy = queue.popleft()
        pixels[cx, cy] = (0, 0, 0, 0)
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx]:
                if is_bg(*pixels[nx, ny]):
                    visited[ny][nx] = True
                    queue.append((nx, ny))

    # Despill y suavizado de 1-2px junto a transparencia para eliminar halos chroma
    if is_green_key or is_magenta_key:
        for _ in range(2):
            updates = []
            for y in range(1, h - 1):
                for x in range(1, w - 1):
                    r, g, b, a = pixels[x, y]
                    if a == 0:
                        continue
                    near_trans = any(
                        pixels[nx, ny][3] == 0
                        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
                    )
                    if not near_trans:
                        continue
                    if is_green_key and g > max(r, b) + 20:
                        ng = max(r, b)
                        na = 0 if (g - max(r, b)) > 40 else int(a * 0.7)
                        updates.append((x, y, r, ng, b, na))
                    elif is_magenta_key and min(r, b) > g + 20:
                        avg = min(r, b)
                        nr = min(r, g + 15) if r > g + 35 else r
                        nb = min(b, g + 15) if b > g + 35 else b
                        na = 0 if (avg - g) > 40 else int(a * 0.7)
                        updates.append((x, y, nr, g, nb, na))
            for x, y, r, g, b, na in updates:
                pixels[x, y] = (r, g, b, na)

    return rgba


def fit_to_canvas(img: Image.Image, size: int = 64, padding: int = 2) -> Image.Image:
    """Recorta al contenido visible y lo centra en un lienzo cuadrado RGBA."""
    bbox = img.getbbox()
    if not bbox:
        return Image.new("RGBA", (size, size), (0, 0, 0, 0))

    cropped = img.crop(bbox)
    cw, ch = cropped.size
    target = max(1, size - padding * 2)
    scale = min(target / cw, target / ch)
    nw = max(1, int(round(cw * scale)))
    nh = max(1, int(round(ch * scale)))

    resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ox = (size - nw) // 2
    oy = size - padding - nh  # Alinear pies hacia abajo
    canvas.paste(resized, (ox, oy), resized)
    return canvas


def prepare_sprite(src_path: str, dst_path: str, size: int = 64, tolerance: int = 42, chroma: bool = True):
    img = Image.open(src_path)
    cleaned = remove_border_background(img, tolerance=tolerance, chroma=chroma)
    final = fit_to_canvas(cleaned, size=size)
    os.makedirs(os.path.dirname(dst_path) or ".", exist_ok=True)
    final.save(dst_path, "PNG")
    print(f"OK: {src_path} -> {dst_path} ({final.size}, RGBA)")


def optimize_tiles():
    """Optimiza wall_sconce.png y puertas para que ya tengan RGBA y tamaño ligero."""
    sconce_path = "assets/tiles/wall_sconce.png"
    if os.path.exists(sconce_path):
        im = Image.open(sconce_path)
        if im.size[0] > 128 or im.mode != "RGBA":
            cleaned = remove_border_background(im, tolerance=30, chroma=False)
            final = fit_to_canvas(cleaned, size=96, padding=4)
            final.save(sconce_path, "PNG")
            print(f"Optimizado: {sconce_path} -> {final.size} RGBA")

    for door_name in ("door_closed.png", "door_open.png"):
        p = os.path.join("assets/tiles", door_name)
        if os.path.exists(p):
            im = Image.open(p)
            if im.mode != "RGBA":
                cleaned = remove_border_background(im, tolerance=45, chroma=False)
                final = fit_to_canvas(cleaned, size=96, padding=0)
                final.save(p, "PNG")
                print(f"Optimizado: {p} -> {final.size} RGBA")


def main():
    parser = argparse.ArgumentParser(description="Prepara y optimiza sprites RGBA para Angel Dungeon.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_clean = sub.add_parser("clean", help="Limpia fondo y centra un sprite en lienzo cuadrado RGBA.")
    p_clean.add_argument("src")
    p_clean.add_argument("dst")
    p_clean.add_argument("--size", type=int, default=64)
    p_clean.add_argument("--tolerance", type=int, default=42)
    p_clean.add_argument("--no-chroma", action="store_true")

    sub.add_parser("optimize-tiles", help="Optimiza tiles pesados/sin alfa en assets/tiles/.")

    args = parser.parse_args()
    if args.cmd == "clean":
        prepare_sprite(args.src, args.dst, size=args.size, tolerance=args.tolerance, chroma=not args.no_chroma)
    elif args.cmd == "optimize-tiles":
        optimize_tiles()


if __name__ == "__main__":
    main()
