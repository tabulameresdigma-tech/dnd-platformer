import math
import arcade
from src.config import ANGEL_CLASSES, SPELL_COOLDOWN, SPECIAL_COOLDOWN


class AngelPlayer(arcade.SpriteSolidColor):
    def __init__(self, player_id: int, element: str = "fuego", x: float = 480, y: float = 270):
        stats = ANGEL_CLASSES[element]
        super().__init__(width=32, height=32, color=stats["color"])

        self.player_id = player_id
        self.element = element
        self.rol = stats["rol"]
        self.max_hp = stats["hp"]
        self.hp = stats["hp"]
        self.move_speed = stats["speed"]
        self.damage = stats["damage"]
        self.spell_color = stats["color"]

        self.center_x = x
        self.center_y = y

        # Dirección hacia donde apunta por defecto (derecha)
        self.aim_dx = 1.0
        self.aim_dy = 0.0

        self.cooldown_timer = 0.0
        self.special_timer = 0.0
        self.invuln_timer = 0.0

        self.label = arcade.Text(f"P{player_id}", 0, 0, arcade.color.WHITE, 10, anchor_x="center")

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    def set_movement(self, dx: float, dy: float):
        if not self.is_alive:
            self.change_x = 0
            self.change_y = 0
            return

        if dx != 0 or dy != 0:
            length = math.hypot(dx, dy)
            nx, ny = dx / length, dy / length
            self.change_x = nx * self.move_speed
            self.change_y = ny * self.move_speed
            # Actualizar dirección de apuntado al caminar
            self.aim_dx, self.aim_dy = nx, ny
        else:
            self.change_x = 0
            self.change_y = 0

    def can_shoot(self) -> bool:
        return self.is_alive and self.cooldown_timer <= 0

    def reset_cooldown(self):
        self.cooldown_timer = SPELL_COOLDOWN

    def can_use_special(self) -> bool:
        return self.is_alive and self.special_timer <= 0

    def reset_special_cooldown(self):
        self.special_timer = SPECIAL_COOLDOWN

    def take_damage(self, amount: int):
        if not self.is_alive or self.invuln_timer > 0:
            return
        # El Caballero de la Muerte reduce el daño recibido en un 40%
        if self.element == "caballero":
            amount = max(1, int(amount * 0.6))
        self.hp = max(0, self.hp - amount)
        self.invuln_timer = 0.8
        if not self.is_alive:
            self.alpha = 80

    def heal(self, amount: int):
        if not self.is_alive:
            # Revive con el 30% de vida
            self.hp = int(self.max_hp * 0.3)
            self.alpha = 255
        else:
            self.hp = min(self.max_hp, self.hp + amount)

    def update_timers(self, delta_time: float):
        if self.cooldown_timer > 0:
            self.cooldown_timer -= delta_time
        if self.special_timer > 0:
            self.special_timer -= delta_time
        if self.invuln_timer > 0:
            self.invuln_timer -= delta_time

    def draw_hp_bar(self):
        bar_width = 40
        bar_height = 6
        left = self.center_x - bar_width / 2
        bottom = self.top + 8
        hp_ratio = max(0, self.hp / self.max_hp)

        arcade.draw_lbwh_rectangle_filled(left, bottom, bar_width, bar_height, arcade.color.DARK_RED)
        arcade.draw_lbwh_rectangle_filled(left, bottom, bar_width * hp_ratio, bar_height, arcade.color.CYAN)

        self.label.x = self.center_x
        self.label.y = self.top + 18
        self.label.draw()