import math
import random
import arcade

_PARTICLE_TEX_CACHE: dict[tuple, arcade.Texture] = {}


def _get_particle_texture(color, size: int = 12) -> arcade.Texture:
    rgb = tuple(color[:3]) if len(color) >= 3 else (255, 255, 255)
    key = (rgb, size)
    if key not in _PARTICLE_TEX_CACHE:
        _PARTICLE_TEX_CACHE[key] = arcade.make_soft_circle_texture(size, rgb, outer_alpha=0)
    return _PARTICLE_TEX_CACHE[key]


class Particle(arcade.Sprite):
    """Partícula ligera con velocidad, fricción y desvanecimiento."""

    def __init__(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        color,
        size: int = 12,
        lifetime: float = 0.35,
    ):
        super().__init__(_get_particle_texture(color, size))
        self.center_x = x
        self.center_y = y
        self.vx = vx
        self.vy = vy
        self.lifetime = lifetime
        self.max_lifetime = lifetime

    def step(self, delta_time: float) -> bool:
        self.lifetime -= delta_time
        if self.lifetime <= 0:
            return False
        self.center_x += self.vx * delta_time
        self.center_y += self.vy * delta_time
        drag = max(0.0, 1.0 - 4.5 * delta_time)
        self.vx *= drag
        self.vy *= drag
        ratio = max(0.0, self.lifetime / self.max_lifetime)
        self.alpha = int(255 * ratio)
        self.scale = 0.35 + 0.65 * ratio
        return True


class FloatingText:
    """Número de daño o aviso flotante sobre una entidad usando arcade.Text."""

    def __init__(
        self,
        text: str,
        x: float,
        y: float,
        color=arcade.color.WHITE,
        font_size: int = 12,
        lifetime: float = 0.75,
        rise_speed: float = 38.0,
    ):
        self.lifetime = lifetime
        self.max_lifetime = lifetime
        self.rise_speed = rise_speed
        self.base_color = tuple(color[:3]) if len(color) >= 3 else (255, 255, 255)
        self.label = arcade.Text(
            text,
            x,
            y,
            (*self.base_color, 255),
            font_size,
            anchor_x="center",
            bold=True,
        )

    def update(self, delta_time: float) -> bool:
        self.lifetime -= delta_time
        if self.lifetime <= 0:
            return False
        self.label.y += self.rise_speed * delta_time
        alpha = int(255 * max(0.0, self.lifetime / self.max_lifetime))
        self.label.color = (*self.base_color, alpha)
        return True

    def draw(self):
        self.label.draw()


class VFXManager:
    """Coordina partículas, números flotantes y temblor de cámara (screen shake)."""

    def __init__(self):
        self.particles = arcade.SpriteList(use_spatial_hash=False)
        self.floating_texts: list[FloatingText] = []
        self.shake_timer = 0.0
        self.shake_duration = 0.0
        self.shake_intensity = 0.0
        self.shake_offset = (0.0, 0.0)

    def clear(self):
        self.particles.clear()
        self.floating_texts.clear()
        self.shake_timer = 0.0
        self.shake_offset = (0.0, 0.0)

    def burst(
        self,
        x: float,
        y: float,
        color,
        count: int = 10,
        speed: float = 140.0,
        size: int = 12,
        lifetime: float = 0.35,
    ):
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(speed * 0.35, speed)
            p = Particle(
                x,
                y,
                math.cos(ang) * spd,
                math.sin(ang) * spd,
                color,
                size=size,
                lifetime=random.uniform(lifetime * 0.7, lifetime * 1.15),
            )
            self.particles.append(p)

    def ring_burst(
        self,
        x: float,
        y: float,
        color,
        count: int = 16,
        speed: float = 160.0,
        size: int = 14,
        lifetime: float = 0.4,
    ):
        for i in range(count):
            ang = (i / count) * math.tau
            p = Particle(
                x,
                y,
                math.cos(ang) * speed,
                math.sin(ang) * speed,
                color,
                size=size,
                lifetime=lifetime,
            )
            self.particles.append(p)

    def spawn_text(
        self,
        text: str,
        x: float,
        y: float,
        color=arcade.color.WHITE,
        font_size: int = 12,
        lifetime: float = 0.75,
    ):
        jitter_x = random.uniform(-10, 10)
        self.floating_texts.append(
            FloatingText(text, x + jitter_x, y, color=color, font_size=font_size, lifetime=lifetime)
        )

    def add_shake(self, intensity: float = 6.0, duration: float = 0.2):
        if intensity >= self.shake_intensity or self.shake_timer <= 0:
            self.shake_intensity = intensity
            self.shake_duration = duration
            self.shake_timer = duration

    def update(self, delta_time: float):
        for p in list(self.particles):
            if not p.step(delta_time):
                p.remove_from_sprite_lists()

        for ft in list(self.floating_texts):
            if not ft.update(delta_time):
                self.floating_texts.remove(ft)

        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - delta_time)
            decay = self.shake_timer / max(0.001, self.shake_duration)
            mag = self.shake_intensity * decay
            self.shake_offset = (random.uniform(-mag, mag), random.uniform(-mag, mag))
        else:
            self.shake_offset = (0.0, 0.0)

    def draw(self):
        self.particles.draw()
        for ft in self.floating_texts:
            ft.draw()
