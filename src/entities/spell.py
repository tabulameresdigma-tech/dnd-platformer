import math
import arcade
from PIL import Image, ImageDraw

_SPELL_TEX_CACHE: dict[tuple, arcade.Texture] = {}
_SLASH_TEX: arcade.Texture | None = None


def _get_spell_texture(color, size: int) -> arcade.Texture:
    rgb = tuple(color[:3]) if len(color) >= 3 else (255, 255, 255)
    key = (rgb, size)
    if key in _SPELL_TEX_CACHE:
        return _SPELL_TEX_CACHE[key]

    canvas_size = max(16, int(size * 1.8))
    img = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = canvas_size / 2.0

    # Halo exterior brillante + núcleo claro
    r_out = canvas_size * 0.48
    r_mid = canvas_size * 0.34
    r_core = canvas_size * 0.18
    d.ellipse((c - r_out, c - r_out, c + r_out, c + r_out), fill=(*rgb, 95))
    d.ellipse((c - r_mid, c - r_mid, c + r_mid, c + r_mid), fill=(*rgb, 230))
    d.ellipse((c - r_core, c - r_core, c + r_core, c + r_core), fill=(255, 255, 240, 255))

    tex = arcade.Texture(name=f"spell_{rgb}_{size}", image=img)
    _SPELL_TEX_CACHE[key] = tex
    return tex


def _get_slash_texture() -> arcade.Texture:
    global _SLASH_TEX
    if _SLASH_TEX is not None:
        return _SLASH_TEX

    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Arco de espadazo rúnico mirando hacia la derecha
    d.pieslice((6, 6, 58, 58), start=-60, end=60, fill=(110, 195, 255, 195))
    d.pieslice((12, 10, 54, 54), start=-52, end=52, fill=(220, 245, 255, 235))
    d.ellipse((4, 14, 42, 50), fill=(0, 0, 0, 0))

    _SLASH_TEX = arcade.Texture(name="melee_slash_arc", image=img)
    return _SLASH_TEX


class Spell(arcade.Sprite):
    def __init__(
        self,
        x: float,
        y: float,
        target_x: float,
        target_y: float,
        speed: float,
        color,
        damage: int,
        element: str,
        size: int = 14,
    ):
        super().__init__(_get_spell_texture(color, size))
        self.center_x = x
        self.center_y = y
        self.damage = damage
        self.element = element
        self.spell_color = color
        self.is_melee = False

        dx = target_x - x
        dy = target_y - y
        angle = math.atan2(dy, dx)

        self.change_x = math.cos(angle) * speed
        self.change_y = math.sin(angle) * speed

    def update(self, delta_time: float = 1 / 60):
        self.center_x += self.change_x
        self.center_y += self.change_y


class MeleeSlash(arcade.Sprite):
    """Espadazo rúnico de corto alcance para el Caballero de la Muerte."""
    def __init__(self, owner, target_x: float, target_y: float, damage: int):
        super().__init__(_get_slash_texture())
        self.owner = owner
        self.damage = damage
        self.element = "caballero"
        self.spell_color = arcade.color.LIGHT_STEEL_BLUE
        self.is_melee = True
        self.lifetime = 0.16
        self.max_lifetime = 0.16
        self.hit_targets = set()  # Evita golpear al mismo enemigo varias veces en un solo tajo

        angle = math.atan2(target_y - owner.center_y, target_x - owner.center_x)
        self.angle = -math.degrees(angle)
        self.offset_x = math.cos(angle) * 38
        self.offset_y = math.sin(angle) * 38
        self.center_x = owner.center_x + self.offset_x
        self.center_y = owner.center_y + self.offset_y

    def update(self, delta_time: float = 1 / 60):
        self.center_x = self.owner.center_x + self.offset_x
        self.center_y = self.owner.center_y + self.offset_y
        self.lifetime -= delta_time
        if self.lifetime <= 0:
            self.remove_from_sprite_lists()
        else:
            self.alpha = int(255 * (self.lifetime / self.max_lifetime))
