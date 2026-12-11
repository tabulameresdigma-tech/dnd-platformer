import math
import arcade
from src.config import ANGEL_CLASSES, SPELL_COOLDOWN, SPECIAL_COOLDOWN
from src.graphics.animation import AnimatedSprite


class AngelPlayer(AnimatedSprite):
    def __init__(self, player_id: int, element: str = "fuego", x: float = 480, y: float = 270):
        stats = ANGEL_CLASSES[element]
        super().__init__(
            sprite_dir=f"assets/sprites/players/{element}",
            display_size=54,
            hitbox_size=28,
            fallback_color=stats["color"],
        )

        self.player_id = player_id
        self.element = element
        self.rol = stats["rol"]
        self.max_hp = stats["hp"]
        self.hp = stats["hp"]
        self.move_speed = stats["speed"]
        self.damage = stats["damage"]
        self.spell_color = stats["color"]
        self.special_cooldown_duration = SPECIAL_COOLDOWN

        self.center_x = x
        self.center_y = y

        # Dirección hacia donde apunta por defecto (derecha)
        self.aim_dx = 1.0
        self.aim_dy = 0.0

        self.cooldown_timer = 0.0
        self.special_timer = 0.0
        self.invuln_timer = 0.0

        # Progresión cooperativa con oro y mejoras de tienda
        self.gold = 0
        self.upgrade_levels = {
            "damage": 0,
            "max_hp": 0,
            "speed": 0,
            "cooldown": 0,
        }

        self.label = arcade.Text(f"P{player_id}", 0, 0, arcade.color.WHITE, 10, anchor_x="center")

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    def add_gold(self, amount: int):
        if amount > 0:
            self.gold += amount

    def get_upgrade_level(self, upgrade_id: str) -> int:
        return self.upgrade_levels.get(upgrade_id, 0)

    def get_upgrade_cost(self, upgrade_cfg: dict) -> int | None:
        if upgrade_cfg.get("repeatable", False):
            return upgrade_cfg["costs"][0]
        level = self.get_upgrade_level(upgrade_cfg["id"])
        costs = upgrade_cfg["costs"]
        if level >= len(costs):
            return None
        return costs[level]

    def buy_upgrade(self, upgrade_cfg: dict, all_players=None) -> tuple[bool, str]:
        up_id = upgrade_cfg["id"]
        cost = self.get_upgrade_cost(upgrade_cfg)
        if cost is None:
            return False, "Mejora al nivel máximo"
        if self.gold < cost:
            return False, f"Necesitas {cost} oro (tienes {self.gold})"

        if up_id == "heal":
            # Primero busca un aliado caído para revivirlo al 50% de vida
            fallen = [p for p in (all_players or []) if not p.is_alive]
            if fallen:
                ally = fallen[0]
                self.gold -= cost
                ally.hp = max(1, int(ally.max_hp * 0.5))
                ally.alpha = 255
                return True, f"P{ally.player_id} revivido con {ally.hp} HP"
            if self.hp >= self.max_hp:
                return False, "Ya tienes la vida al máximo"
            self.gold -= cost
            self.heal(50)
            return True, f"P{self.player_id} curado (+50 HP)"

        self.gold -= cost
        self.upgrade_levels[up_id] = self.get_upgrade_level(up_id) + 1

        if up_id == "damage":
            self.damage += 5
            return True, f"P{self.player_id}: Daño aumentado a {self.damage}"
        if up_id == "max_hp":
            self.max_hp += 30
            self.hp = min(self.max_hp, self.hp + 30)
            return True, f"P{self.player_id}: Vida máx. {self.max_hp} HP"
        if up_id == "speed":
            self.move_speed = round(self.move_speed + 0.5, 2)
            return True, f"P{self.player_id}: Velocidad {self.move_speed}"
        if up_id == "cooldown":
            self.special_cooldown_duration = max(1.0, round(self.special_cooldown_duration * 0.85, 2))
            return True, f"P{self.player_id}: Cooldown especial {self.special_cooldown_duration}s"

        return False, "Mejora desconocida"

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
        self.special_timer = self.special_cooldown_duration

    def take_damage(self, amount: int) -> int:
        if not self.is_alive or self.invuln_timer > 0:
            return 0
        # El Caballero de la Muerte reduce el daño recibido en un 40%
        if self.element == "caballero":
            amount = max(1, int(amount * 0.6))
        self.hp = max(0, self.hp - amount)
        self.invuln_timer = 0.8
        self.trigger_hit_flash()
        if not self.is_alive:
            self.alpha = 80
        return amount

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
        self.update_animation(delta_time)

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
