import math
import random
import arcade
from PIL import Image, ImageDraw
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT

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


class LightningBeam:
    """Rayo direccional perforante de alto voltaje del Mago de Rayo que atraviesa múltiples objetivos."""

    def __init__(
        self,
        start_x: float,
        start_y: float,
        target_x: float,
        target_y: float,
        room,
        damage: int,
        width: float = 34.0,
        max_length: float = 760.0,
        duration: float = 0.30,
    ):
        self.start_x = start_x
        self.start_y = start_y
        self.damage = damage
        self.width = width
        self.duration = duration
        self.timer = duration

        dx = target_x - start_x
        dy = target_y - start_y
        dist = math.hypot(dx, dy)
        if dist < 1e-4:
            dx, dy, dist = 1.0, 0.0, 1.0
        self.dir_x = dx / dist
        self.dir_y = dy / dist

        # Raycast contra los bordes de la sala y muros sólidos (atraviesa enemigos y tentáculos)
        max_w = getattr(room, "pixel_width", SCREEN_WIDTH) if room is not None else SCREEN_WIDTH
        max_h = getattr(room, "pixel_height", SCREEN_HEIGHT) if room is not None else SCREEN_HEIGHT
        end_x, end_y = start_x, start_y
        step = 12.0
        traveled = 0.0
        while traveled < max_length:
            traveled += step
            nx = start_x + self.dir_x * traveled
            ny = start_y + self.dir_y * traveled
            if nx < 24 or nx > max_w - 24 or ny < 24 or ny > max_h - 24:
                end_x, end_y = nx, ny
                break
            if room is not None and room._to_cell(nx, ny) in room.blocked_cells:
                end_x, end_y = nx, ny
                break
            end_x, end_y = nx, ny

        self.end_x = end_x
        self.end_y = end_y
        self.length = max(1.0, math.hypot(self.end_x - self.start_x, self.end_y - self.start_y))
        self.bolt_points = self._build_jagged_points()
        self.side_bolt_points = self._build_jagged_points(jitter=13.0)

    def _build_jagged_points(self, jitter: float = 9.0) -> list[tuple[float, float]]:
        segments = max(6, int(self.length // 28))
        px = -self.dir_y
        py = self.dir_x
        pts = [(self.start_x, self.start_y)]
        for i in range(1, segments):
            t = i / segments
            bx = self.start_x + (self.end_x - self.start_x) * t
            by = self.start_y + (self.end_y - self.start_y) * t
            off = random.uniform(-jitter, jitter)
            pts.append((bx + px * off, by + py * off))
        pts.append((self.end_x, self.end_y))
        return pts

    def hits_point(self, x: float, y: float, extra_radius: float = 20.0) -> bool:
        """Devuelve True si el punto (enemigo/jefe/tentáculo) queda atravesado por el rayo."""
        vx = self.end_x - self.start_x
        vy = self.end_y - self.start_y
        seg_len_sq = vx * vx + vy * vy
        if seg_len_sq <= 1e-6:
            return False
        t = ((x - self.start_x) * vx + (y - self.start_y) * vy) / seg_len_sq
        t = max(0.0, min(1.0, t))
        proj_x = self.start_x + t * vx
        proj_y = self.start_y + t * vy
        return math.hypot(x - proj_x, y - proj_y) <= (self.width * 0.5 + extra_radius)

    def update(self, delta_time: float) -> bool:
        self.timer -= delta_time
        if self.timer <= 0:
            return False
        # Re-generar chispa eléctrica cada frame para efecto vivo
        self.bolt_points = self._build_jagged_points(jitter=8.0)
        self.side_bolt_points = self._build_jagged_points(jitter=14.0)
        return True

    def draw(self):
        ratio = max(0.0, self.timer / self.duration)
        # Halo exterior cian
        arcade.draw_line(
            self.start_x,
            self.start_y,
            self.end_x,
            self.end_y,
            (80, 220, 255, int(130 * ratio)),
            max(4, self.width * 0.85 * ratio),
        )
        # Arco secundario eléctrico
        if len(self.side_bolt_points) >= 2:
            arcade.draw_line_strip(self.side_bolt_points, (140, 240, 255, int(200 * ratio)), max(1.5, 3.0 * ratio))
        # Rayo principal dorado brillante
        if len(self.bolt_points) >= 2:
            arcade.draw_line_strip(self.bolt_points, (255, 240, 80, int(255 * ratio)), max(2.5, 6.5 * ratio))
            arcade.draw_line_strip(self.bolt_points, (255, 255, 255, int(245 * ratio)), max(1.5, 2.8 * ratio))
        # Destello en origen e impacto final
        arcade.draw_circle_filled(self.start_x, self.start_y, 16 * ratio, (255, 250, 180, int(210 * ratio)))
        arcade.draw_circle_filled(self.end_x, self.end_y, 20 * ratio, (120, 235, 255, int(200 * ratio)))
