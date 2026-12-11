import os
import arcade
from PIL import Image
from src.config import TILE_SIZE
from src.paths import resource_path

_SCONCE_TEX = None

def _load_sconce_texture():
    global _SCONCE_TEX
    if _SCONCE_TEX is not None:
        return _SCONCE_TEX

    path = resource_path("assets/tiles/wall_sconce.png")
    if os.path.exists(path):
        try:
            pil_img = Image.open(path)
            if pil_img.mode == "RGBA":
                _SCONCE_TEX = arcade.load_texture(path)
            else:
                pil_img = pil_img.convert("RGBA")
                width, height = pil_img.size
                pixels = pil_img.load()
                for x in range(width):
                    for y in range(height):
                        r, g, b, a = pixels[x, y]
                        if r < 20 and g < 20 and b < 20:
                            pixels[x, y] = (255, 255, 255, 0)
                _SCONCE_TEX = arcade.Texture(name="wall_sconce_transparent", image=pil_img)
        except Exception as e:
            print(f"Error al procesar transparencia de la antorcha: {e}")
            _SCONCE_TEX = arcade.load_texture(path)
    return _SCONCE_TEX

class WallSconce(arcade.Sprite):
    """Lámpara de pared decorativa estática con fondo transparente."""
    def __init__(self, x: float, y: float):
        tex = _load_sconce_texture()
        if tex:
            super().__init__(tex)
        else:
            super().__init__()
        
        self.scale = TILE_SIZE / self.width if self.width > 0 else 1.0
        self.center_x = x
        self.center_y = y