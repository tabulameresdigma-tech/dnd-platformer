import math
import arcade
from PIL import Image, ImageDraw

_TRAP_TEX_CACHE: dict[str, arcade.Texture] = {}


def _get_crusher_texture(width: int) -> arcade.Texture:
    w = max(48, int(width))
    key = f"crusher_{w}"
    if key in _TRAP_TEX_CACHE:
        return _TRAP_TEX_CACHE[key]

    h = 30
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Viga de piedra y hierro oscuro
    d.rounded_rectangle((2, 2, w - 2, 20), radius=4, fill=(68, 66, 86, 255), outline=(145, 148, 175, 255), width=2)
    # Remaches metálicos
    for rx in range(12, w - 10, 22):
        d.ellipse((rx - 3, 8, rx + 3, 14), fill=(185, 190, 210, 255))
    # Púas metálicas afiladas en la parte inferior
    for sx in range(8, w - 8, 14):
        d.polygon([(sx - 5, 20), (sx + 5, 20), (sx, h - 1)], fill=(195, 205, 220, 255), outline=(40, 42, 56, 255))

    tex = arcade.Texture(name=key, image=img)
    _TRAP_TEX_CACHE[key] = tex
    return tex


def _get_arrow_box_texture() -> arcade.Texture:
    key = "arrow_trap_box"
    if key in _TRAP_TEX_CACHE:
        return _TRAP_TEX_CACHE[key]

    img = Image.new("RGBA", (38, 38), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((3, 3, 35, 35), radius=5, fill=(84, 52, 56, 255), outline=(190, 145, 92, 255), width=2)
    # Ranura de disparo + gema carmesí
    d.rectangle((14, 24, 24, 34), fill=(20, 14, 18, 255), outline=(150, 110, 75, 255))
    d.ellipse((14, 10, 24, 20), fill=(220, 45, 65, 255), outline=(255, 180, 180, 255))
    tex = arcade.Texture(name=key, image=img)
    _TRAP_TEX_CACHE[key] = tex
    return tex


def _get_dart_texture() -> arcade.Texture:
    """Dardo/flecha emplumada apuntando hacia la derecha (+X) para rotar según dirección."""
    key = "trap_dart_arrow"
    if key in _TRAP_TEX_CACHE:
        return _TRAP_TEX_CACHE[key]

    img = Image.new("RGBA", (34, 18), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Plumas carmesí traseras
    d.polygon([(2, 3), (11, 8), (6, 9), (11, 10), (2, 15), (5, 9)], fill=(215, 45, 65, 255), outline=(90, 18, 28, 255))
    # Asta de madera oscura
    d.rectangle((6, 7, 24, 11), fill=(150, 102, 56, 255), outline=(58, 36, 20, 255))
    # Punta metálica afilada con brillo
    d.polygon([(22, 3), (33, 9), (22, 15), (25, 9)], fill=(215, 228, 242, 255), outline=(55, 65, 82, 255))
    d.line((25, 8, 31, 9), fill=(255, 255, 255, 240), width=1)

    tex = arcade.Texture(name=key, image=img)
    _TRAP_TEX_CACHE[key] = tex
    return tex


def _get_fireball_texture(size: int = 34) -> arcade.Texture:
    s = max(28, int(size))
    key = f"bouncing_fireball_{s}"
    if key in _TRAP_TEX_CACHE:
        return _TRAP_TEX_CACHE[key]

    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = s / 2.0

    # Aura de calor exterior
    r_aura = s * 0.48
    d.ellipse((c - r_aura, c - r_aura, c + r_aura, c + r_aura), fill=(255, 75, 15, 90))

    # Corona de llamas en estrella (8 puntas)
    pts = []
    for i in range(16):
        ang = (i / 16.0) * math.tau
        rad = s * (0.47 if i % 2 == 0 else 0.30)
        pts.append((c + math.cos(ang) * rad, c + math.sin(ang) * rad))
    d.polygon(pts, fill=(245, 95, 20, 235), outline=(255, 210, 75, 240))

    # Núcleo de magma incandescente
    r_mid = s * 0.27
    r_core = s * 0.14
    d.ellipse((c - r_mid, c - r_mid, c + r_mid, c + r_mid), fill=(255, 175, 35, 255))
    d.ellipse((c - r_core, c - r_core, c + r_core, c + r_core), fill=(255, 252, 215, 255))

    tex = arcade.Texture(name=key, image=img)
    _TRAP_TEX_CACHE[key] = tex
    return tex


class CrushingWall(arcade.Sprite):
    """Pared móvil con púas que baja y mata instantáneamente al contacto."""
    def __init__(self, x: float, start_y: float, width: float, min_y: float, speed: float = 0.85):
        super().__init__(_get_crusher_texture(int(width)))
        self.center_x = x
        self.start_y = start_y
        self.center_y = start_y
        self.min_y = min_y
        self.speed = speed
        self.going_down = True

    def update_trap(self, delta_time: float, wall_list: arcade.SpriteList):
        if self.going_down:
            self.center_y -= self.speed
            if self.center_y <= self.min_y:
                self.going_down = False
        else:
            self.center_y += self.speed * 2.5
            if self.center_y >= self.start_y:
                self.center_y = self.start_y
                self.going_down = True


class ArrowProjectile(arcade.Sprite):
    """Dardo/flecha emplumada disparada por la caja lanzadora."""
    def __init__(self, x: float, y: float, dx: float, dy: float, speed: float = 6.5, damage: int = 20):
        super().__init__(_get_dart_texture())
        self.center_x = x
        self.center_y = y
        self.change_x = dx * speed
        self.change_y = dy * speed
        self.damage = damage
        self.angle = -math.degrees(math.atan2(dy, dx))

    def update(self, delta_time: float = 1 / 60):
        self.center_x += self.change_x
        self.center_y += self.change_y


class ArrowTrap(arcade.Sprite):
    """Caja fija que dispara dardos/flechas en una dirección cada cierto tiempo."""
    def __init__(
        self,
        x: float,
        y: float,
        dx: float = 0,
        dy: float = -1,
        interval: float = 1.6,
        speed: float = 6.5,
        damage: int = 20,
    ):
        super().__init__(_get_arrow_box_texture())
        self.center_x = x
        self.center_y = y
        self.dx = dx
        self.dy = dy
        self.interval = interval
        self.arrow_speed = speed
        self.arrow_damage = damage
        self.timer = interval * 0.5

    def update_trap(self, delta_time: float, projectile_list: arcade.SpriteList):
        self.timer -= delta_time
        if self.timer <= 0:
            self.timer = self.interval
            offset_x = self.dx * 18
            offset_y = self.dy * 18
            arrow = ArrowProjectile(
                self.center_x + offset_x,
                self.center_y + offset_y,
                self.dx,
                self.dy,
                speed=self.arrow_speed,
                damage=self.arrow_damage,
            )
            projectile_list.append(arrow)


class BouncingFireball(arcade.Sprite):
    """Bola de fuego solar giratoria que rebota contra las paredes dejando chispas."""
    def __init__(self, x: float, y: float, vx: float = 3.2, vy: float = 2.8, size: int = 26, damage: int = 20):
        super().__init__(_get_fireball_texture(max(30, size + 10)))
        self.center_x = x
        self.center_y = y
        self.change_x = vx
        self.change_y = vy
        self.damage = damage
        self._trail_timer = 0.0

    def update_trap(self, delta_time: float, wall_list: arcade.SpriteList, vfx=None):
        self.angle += 320.0 * delta_time
        self._trail_timer += delta_time
        if vfx and self._trail_timer >= 0.055:
            self._trail_timer = 0.0
            vfx.burst(self.center_x, self.center_y, arcade.color.ORANGE, count=2, speed=45, size=8, lifetime=0.22)

        bounced = False
        self.center_x += self.change_x
        if arcade.check_for_collision_with_list(self, wall_list):
            self.center_x -= self.change_x
            self.change_x *= -1
            bounced = True

        self.center_y += self.change_y
        if arcade.check_for_collision_with_list(self, wall_list):
            self.center_y -= self.change_y
            self.change_y *= -1
            bounced = True

        if bounced and vfx:
            vfx.burst(self.center_x, self.center_y, arcade.color.GOLD, count=6, speed=110, size=9, lifetime=0.25)
