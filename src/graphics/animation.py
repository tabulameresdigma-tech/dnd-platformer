import math
import os
import arcade
from PIL import Image
from src.paths import resource_path

_ANIM_CACHE: dict[tuple[str, int], dict[str, list[arcade.Texture]]] = {}


def _load_strip_frames(path: str, frame_size: int = 64) -> list[arcade.Texture]:
    """Carga un PNG como 1 frame o como tira horizontal de frames cuadrados (N*size x size)."""
    if not os.path.exists(path):
        return []

    img = Image.open(path).convert("RGBA")
    w, h = img.size
    if w <= 0 or h <= 0:
        return []

    # Si es tira horizontal (ej. 128x64, 256x64), dividir en cuadros de h x h
    if w >= h * 2 and w % h == 0:
        num_frames = w // h
        frames = []
        for i in range(num_frames):
            crop = img.crop((i * h, 0, (i + 1) * h, h))
            frames.append(arcade.Texture(name=f"{path}#f{i}", image=crop))
        return frames

    return [arcade.Texture(name=path, image=img)]


def load_character_animations(sprite_dir: str, fallback_color=arcade.color.WHITE, fallback_size: int = 48) -> dict[str, list[arcade.Texture]]:
    """
    Carga animaciones desde una carpeta de personaje:
      - idle.png (1 o más frames horizontales)
      - walk.png (opcional; si falta usa idle)
      - attack.png (opcional; si falta usa idle)
      - sprite.png (atajo de 1 solo frame para todas las animaciones)
    Si no existe ningún archivo, genera una textura de respaldo limpia.
    """
    cache_key = (sprite_dir, fallback_size)
    if cache_key in _ANIM_CACHE:
        return _ANIM_CACHE[cache_key]

    resolved_dir = resource_path(sprite_dir)
    base_frames = _load_strip_frames(os.path.join(resolved_dir, "idle.png"))
    if not base_frames:
        base_frames = _load_strip_frames(os.path.join(resolved_dir, "sprite.png"))

    if not base_frames:
        tex = arcade.make_soft_square_texture(fallback_size, fallback_color)
        base_frames = [tex]

    walk_frames = _load_strip_frames(os.path.join(resolved_dir, "walk.png")) or list(base_frames)
    attack_frames = _load_strip_frames(os.path.join(resolved_dir, "attack.png")) or list(base_frames)

    anims = {
        "idle": base_frames,
        "walk": walk_frames,
        "attack": attack_frames,
    }
    _ANIM_CACHE[cache_key] = anims
    return anims


class AnimatedSprite(arcade.Sprite):
    """
    Sprite 2D con soporte para:
    - Spritesheets multi-frame (idle, walk, attack) o sprite único (sprite.png)
    - Animación sutil procedural (respiración en idle, rebote al caminar, impulso al atacar)
      cuando se usa un solo frame
    - Volteo horizontal automático según dirección de movimiento/apuntado
    - Hitbox física consistente independiente del tamaño visual del chibi
    """

    def __init__(
        self,
        sprite_dir: str,
        display_size: int = 56,
        hitbox_size: int = 30,
        fallback_color=arcade.color.WHITE,
        scale_x_sign: int = 1,
    ):
        self._anims_right = load_character_animations(sprite_dir, fallback_color=fallback_color, fallback_size=display_size)
        self._anims_left = {
            state: [tex.flip_left_right() for tex in frames]
            for state, frames in self._anims_right.items()
        }

        super().__init__(self._anims_right["idle"][0])

        self._display_size = display_size
        self._hitbox_size = hitbox_size
        self.facing_right = scale_x_sign >= 0
        self.anim_state = "idle"
        self.anim_time = 0.0
        self.attack_anim_timer = 0.0
        self.hit_flash_timer = 0.0

        self._base_scale = display_size / max(1, self.texture.width)
        self.scale = self._base_scale
        self._apply_consistent_hitbox()

    def _apply_consistent_hitbox(self):
        """Fija una hitbox centrada compacta en espacio local para colisiones suaves con muros."""
        half = (self._hitbox_size / 2.0) / max(0.001, self._base_scale)
        self.hit_box = arcade.hitbox.HitBox([
            (-half, -half),
            (half, -half),
            (half, half),
            (-half, half),
        ])

    def trigger_attack_animation(self, duration: float = 0.22):
        self.attack_anim_timer = duration

    def trigger_hit_flash(self, duration: float = 0.14):
        self.hit_flash_timer = duration

    def update_animation(self, delta_time: float = 1 / 60):
        self.anim_time += delta_time

        if self.attack_anim_timer > 0:
            self.attack_anim_timer = max(0.0, self.attack_anim_timer - delta_time)

        if self.hit_flash_timer > 0:
            self.hit_flash_timer = max(0.0, self.hit_flash_timer - delta_time)

        # Dirección horizontal
        if self.change_x > 0.1:
            self.facing_right = True
        elif self.change_x < -0.1:
            self.facing_right = False

        moving = abs(self.change_x) > 0.05 or abs(self.change_y) > 0.05
        if self.attack_anim_timer > 0:
            self.anim_state = "attack"
        elif moving:
            self.anim_state = "walk"
        else:
            self.anim_state = "idle"

        bank = self._anims_right if self.facing_right else self._anims_left
        frames = bank[self.anim_state]

        fps = 10.0 if self.anim_state == "attack" else (8.0 if self.anim_state == "walk" else 4.0)
        frame_idx = int(self.anim_time * fps) % len(frames)
        self.texture = frames[frame_idx]

        # Movimiento sutil de squash-and-stretch / inclinación (da vida incluso con 1 frame)
        if self.anim_state == "attack":
            self.scale = (self._base_scale * 1.12, self._base_scale * 0.94)
            self.angle = -8 if self.facing_right else 8
        elif self.anim_state == "walk":
            bob = math.sin(self.anim_time * 14.0)
            self.scale = (self._base_scale * (1.0 + 0.04 * bob), self._base_scale * (1.0 - 0.04 * bob))
            self.angle = bob * 5.0
        else:
            breathe = math.sin(self.anim_time * 3.5)
            self.scale = (self._base_scale * (1.0 - 0.02 * breathe), self._base_scale * (1.0 + 0.025 * breathe))
            self.angle = 0.0

        # Destello rojo/blanco breve al recibir golpe
        if self.hit_flash_timer > 0:
            self.color = (255, 140, 140, int(self.alpha))
        else:
            self.color = (255, 255, 255, int(self.alpha))
