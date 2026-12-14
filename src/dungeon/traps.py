import math
import arcade
from PIL import Image, ImageDraw

_TRAP_TEX_CACHE: dict[str, arcade.Texture] = {}


def _get_crusher_texture(width: int) -> arcade.Texture:
    w = max(48, int(width))
    key = f"crusher_dual_{w}"
    if key in _TRAP_TEX_CACHE:
        return _TRAP_TEX_CACHE[key]

    h = 38
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Púas metálicas afiladas en el borde SUPERIOR (arriba)
    for sx in range(8, w - 8, 14):
        d.polygon([(sx - 5, 10), (sx + 5, 10), (sx, 0)], fill=(205, 214, 228, 255), outline=(40, 42, 56, 255))
    # Viga central de piedra y hierro oscuro con remaches
    d.rounded_rectangle((2, 10, w - 2, 28), radius=4, fill=(68, 66, 86, 255), outline=(155, 158, 185, 255), width=2)
    for rx in range(12, w - 10, 22):
        d.ellipse((rx - 3, 16, rx + 3, 22), fill=(195, 200, 220, 255))
    # Púas metálicas afiladas en el borde INFERIOR (abajo)
    for sx in range(8, w - 8, 14):
        d.polygon([(sx - 5, 28), (sx + 5, 28), (sx, h - 1)], fill=(205, 214, 228, 255), outline=(40, 42, 56, 255))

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
    """Pared móvil veloz con púas en ambos lados (arriba y abajo) que mata instantáneamente al contacto."""
    def __init__(self, x: float, start_y: float, width: float, min_y: float, speed: float = 2.2):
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
                self.center_y = self.min_y
                self.going_down = False
        else:
            self.center_y += self.speed * 1.45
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
    """Bola de fuego solar giratoria que rebota contra las paredes dejando chispas (anti-atasco)."""
    def __init__(self, x: float, y: float, vx: float = 3.2, vy: float = 2.8, size: int = 26, damage: int = 20):
        super().__init__(_get_fireball_texture(max(30, size + 10)))
        self.center_x = x
        self.center_y = y
        self.change_x = vx
        self.change_y = vy
        self.damage = damage
        self._trail_timer = 0.0
        # Hitbox compacto centrado en el núcleo para no atascarse en esquinas de pilares
        r = max(10.0, size * 0.42)
        self.hit_box = arcade.hitbox.HitBox([(-r, -r), (r, -r), (r, r), (-r, r)])

    def _rescue_if_embedded(self, wall_list: arcade.SpriteList):
        """Si por cualquier razón naciera superpuesta con un muro/pilar, la empuja a la celda libre más cercana."""
        hits = arcade.check_for_collision_with_list(self, wall_list)
        if not hits:
            return
        w = hits[0]
        dx = self.center_x - w.center_x
        dy = self.center_y - w.center_y
        if abs(dx) >= abs(dy):
            step = 1.0 if dx >= 0 else -1.0
            for _ in range(12):
                self.center_x += step * 8.0
                if not arcade.check_for_collision_with_list(self, wall_list):
                    return
        else:
            step = 1.0 if dy >= 0 else -1.0
            for _ in range(12):
                self.center_y += step * 8.0
                if not arcade.check_for_collision_with_list(self, wall_list):
                    return

    def update_trap(self, delta_time: float, wall_list: arcade.SpriteList, vfx=None):
        self._rescue_if_embedded(wall_list)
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


def _get_firebar_pivot_texture() -> arcade.Texture:
    key = "firebar_pivot"
    if key in _TRAP_TEX_CACHE:
        return _TRAP_TEX_CACHE[key]
    img = Image.new("RGBA", (36, 36), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((2, 2, 34, 34), radius=6, fill=(58, 42, 54, 255), outline=(235, 165, 68, 255), width=2)
    d.ellipse((9, 9, 27, 27), fill=(195, 58, 24, 255), outline=(255, 224, 96, 255), width=2)
    d.ellipse((14, 14, 22, 22), fill=(255, 245, 185, 255))
    tex = arcade.Texture(name=key, image=img)
    _TRAP_TEX_CACHE[key] = tex
    return tex


class RotatingFireBar:
    """Tira de fuego giratoria estilo castillos de Mario Bros: ancla central + cadena de esferas de fuego girando."""

    def __init__(
        self,
        x: float,
        y: float,
        orb_count: int = 6,
        spacing: float = 24.0,
        angular_speed: float = 1.55,
        start_angle: float = 0.0,
        arms: int = 1,
        damage: int = 20,
    ):
        self.center_x = x
        self.center_y = y
        self.orb_count = max(3, int(orb_count))
        self.spacing = float(spacing)
        self.angular_speed = float(angular_speed)
        self.angle = float(start_angle)
        self.arms = max(1, min(2, int(arms)))
        self.damage = int(damage)
        self._orb_spin = 0.0

    def get_orb_positions(self) -> list[tuple[float, float]]:
        pts: list[tuple[float, float]] = []
        for arm in range(self.arms):
            a = self.angle + arm * math.pi
            ca, sa = math.cos(a), math.sin(a)
            for i in range(1, self.orb_count + 1):
                pts.append((self.center_x + ca * (i * self.spacing), self.center_y + sa * (i * self.spacing)))
        return pts

    def update_trap(self, delta_time: float):
        self.angle = (self.angle + self.angular_speed * delta_time) % math.tau
        self._orb_spin = (self._orb_spin + 340.0 * delta_time) % 360.0

    def hits_player(self, player) -> bool:
        if not player.is_alive:
            return False
        for ox, oy in self.get_orb_positions():
            if math.hypot(player.center_x - ox, player.center_y - oy) <= 23.0:
                return True
        return False

    def draw(self):
        draw_rotating_firebar(
            self.center_x,
            self.center_y,
            self.angle,
            self.orb_count,
            self.spacing,
            self.arms,
            self._orb_spin,
        )

    def to_net_dict(self) -> dict:
        return {
            "x": round(self.center_x, 1),
            "y": round(self.center_y, 1),
            "a": round(self.angle, 3),
            "n": self.orb_count,
            "sp": self.spacing,
            "ar": self.arms,
            "os": round(self._orb_spin, 1),
        }


def draw_rotating_firebar(
    cx: float,
    cy: float,
    angle: float,
    orb_count: int = 8,
    spacing: float = 26.0,
    arms: int = 1,
    orb_spin: float = 0.0,
):
    """Render compartido (local y Online) de una Tira de Fuego Giratoria grande y rápida estilo Mario Bros."""
    orb_tex = _get_fireball_texture(30)
    piv_tex = _get_firebar_pivot_texture()

    for arm in range(arms):
        a = angle + arm * math.pi
        ca, sa = math.cos(a), math.sin(a)
        end_x = cx + ca * (orb_count * spacing)
        end_y = cy + sa * (orb_count * spacing)
        # Cadena ardiente intensa que une visualmente las esferas de fuego
        arcade.draw_line(cx, cy, end_x, end_y, (255, 130, 35, 175), 5.0)
        for i in range(1, orb_count + 1):
            ox = cx + ca * (i * spacing)
            oy = cy + sa * (i * spacing)
            arcade.draw_texture_rect(orb_tex, arcade.LBWH(ox - 15, oy - 15, 30, 30), angle=orb_spin + i * 25.0)

    arcade.draw_texture_rect(piv_tex, arcade.LBWH(cx - 19, cy - 19, 38, 38))
