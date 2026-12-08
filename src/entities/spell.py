import math
import arcade


class Spell(arcade.SpriteSolidColor):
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
        super().__init__(width=size, height=size, color=color)
        self.center_x = x
        self.center_y = y
        self.damage = damage
        self.element = element
        self.is_melee = False

        dx = target_x - x
        dy = target_y - y
        angle = math.atan2(dy, dx)

        self.change_x = math.cos(angle) * speed
        self.change_y = math.sin(angle) * speed

    def update(self, delta_time: float = 1 / 60):
        self.center_x += self.change_x
        self.center_y += self.change_y


class MeleeSlash(arcade.SpriteSolidColor):
    """Espadazo de corto alcance para el Caballero de la Muerte."""
    def __init__(self, owner, target_x: float, target_y: float, damage: int):
        super().__init__(width=46, height=46, color=arcade.color.LIGHT_STEEL_BLUE)
        self.owner = owner
        self.damage = damage
        self.element = "caballero"
        self.is_melee = True
        self.lifetime = 0.15
        self.hit_targets = set()  # Evita golpear al mismo enemigo varias veces en un solo tajo

        angle = math.atan2(target_y - owner.center_y, target_x - owner.center_x)
        self.offset_x = math.cos(angle) * 38
        self.offset_y = math.sin(angle) * 38
        self.center_x = owner.center_x + self.offset_x
        self.center_y = owner.center_y + self.offset_y

    def update(self, delta_time: float = 1 / 60):
        # Sigue al Caballero mientras dura el tajo
        self.center_x = self.owner.center_x + self.offset_x
        self.center_y = self.owner.center_y + self.offset_y
        self.lifetime -= delta_time
        if self.lifetime <= 0:
            self.remove_from_sprite_lists()