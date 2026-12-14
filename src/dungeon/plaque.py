import math
import arcade
from PIL import Image, ImageDraw
from src.config import PLAQUE_INTERACT_RADIUS, get_stage_boss_info

_PLAQUE_TEX_CACHE: dict[int, arcade.Texture] = {}


def get_lore_plaque_texture(stage: int) -> arcade.Texture:
    """Genera textura de estela/placa rúnica con el color temático del jefe del stage."""
    info = get_stage_boss_info(stage)
    key = info["stage"]
    if key in _PLAQUE_TEX_CACHE:
        return _PLAQUE_TEX_CACHE[key]

    ar, ag, ab = info["door_accent"]
    dr, dg, db = info["door_color"]

    w, h = 40, 48
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Sombra en el suelo
    d.ellipse((5, 37, 35, 46), fill=(0, 0, 0, 120))
    # Pedestal de piedra
    d.rounded_rectangle((7, 34, 33, 42), radius=3, fill=(58, 54, 70, 255), outline=(28, 24, 36, 255), width=2)
    # Cuerpo principal de la lápida/placa con arco superior
    stone_fill = (
        max(32, (dr + 54) // 2),
        max(30, (dg + 50) // 2),
        max(44, (db + 68) // 2),
        255,
    )
    d.rounded_rectangle((9, 8, 31, 36), radius=6, fill=stone_fill, outline=(ar, ag, ab, 255), width=2)
    d.rounded_rectangle((12, 11, 28, 33), radius=4, fill=(26, 22, 36, 235), outline=(ar, ag, ab, 140), width=1)

    # Emblema estelar superior
    d.ellipse((17, 13, 23, 19), fill=(ar, ag, ab, 255))
    # Líneas grabadas simulando inscripción filosófica
    d.line([(14, 22), (26, 22)], fill=(ar, ag, ab, 220), width=2)
    d.line([(15, 26), (25, 26)], fill=(235, 235, 248, 200), width=1)
    d.line([(16, 29), (24, 29)], fill=(235, 235, 248, 170), width=1)

    tex = arcade.Texture(name=f"boss_lore_plaque_{key}", image=img)
    _PLAQUE_TEX_CACHE[key] = tex
    return tex


class BossLorePlaque(arcade.Sprite):
    """Placa interactiva junto a la puerta del jefe que revela su historia y prueba filosófica."""

    def __init__(self, x: float, y: float, stage: int):
        self.stage = stage
        self.boss_info = get_stage_boss_info(stage)
        super().__init__(get_lore_plaque_texture(stage))
        self.center_x = x
        self.center_y = y

        accent = tuple(self.boss_info["door_accent"])
        self.tag_label = arcade.Text(
            "PLACA",
            x,
            y + 28,
            accent,
            8,
            anchor_x="center",
            bold=True,
        )
        self.prompt_label = arcade.Text(
            f"[E / X] Leer placa: {self.boss_info['boss_name']}",
            x,
            y - 34,
            accent,
            10,
            anchor_x="center",
            bold=True,
        )

    def is_player_nearby(self, players, radius: float = PLAQUE_INTERACT_RADIUS) -> bool:
        for p in players:
            if p.is_alive and math.hypot(p.center_x - self.center_x, p.center_y - self.center_y) <= radius:
                return True
        return False

    def draw_overlay(self, players):
        self.tag_label.draw()
        if self.is_player_nearby(players):
            self.prompt_label.draw()
