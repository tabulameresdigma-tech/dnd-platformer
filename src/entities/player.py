import math
import arcade
from src.config import (
    ANGEL_CLASSES,
    SPELL_COOLDOWN,
    SPECIAL_COOLDOWN,
    MAX_POTIONS,
    MAX_POTIONS_PER_STAGE,
    POTION_HEAL_AMOUNT,
)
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

        # Escudo Rúnico activo (habilidad especial de tanque de Jock)
        self.shield_active_timer = 0.0
        self.shield_pulse = 0.0
        self.was_last_hit_blocked = False
        self.block_feedback_cooldown = 0.0

        # Progresión cooperativa: oro, pociones e inventario
        self.gold = 0
        self.potions = 0
        self.potions_bought_this_stage = 0
        self.upgrade_levels = {
            "damage": 0,
            "max_hp": 0,
            "speed": 0,
            "cooldown": 0,
        }

        # Sistema de Reliquias (1 Activa en tecla configurable F + Pasivas acumulables)
        self.active_relic_id: str | None = None
        self.active_relic_timer = 0.0
        self.active_relic_cooldown = 4.0
        self.passive_relics: list[str] = []

        # Estados de habilidades de Reliquias
        self.stampede_timer = 0.0
        self.stampede_vx = 0.0
        self.stampede_vy = 0.0
        self.stampede_hit_ids: set[int] = set()
        self.parry_timer = 0.0
        self.orbit_angle = 0.0
        self.orbit_hit_cooldowns: dict[int, float] = {}
        self.pending_ash_ring_blast = False
        self.solipsia_shot_counter = 0

        self.label = arcade.Text(f"P{player_id}", 0, 0, arcade.color.WHITE, 10, anchor_x="center")

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    @property
    def is_shield_blocking(self) -> bool:
        return self.is_alive and self.shield_active_timer > 0

    def activate_runic_shield(self, duration: float = 3.2):
        """Levanta el escudo rúnico del Caballero de la Muerte (invulnerable a ataques normales/jefe)."""
        self.shield_active_timer = max(self.shield_active_timer, duration)

    def has_passive(self, relic_id: str) -> bool:
        return relic_id in self.passive_relics

    def equip_relic(self, relic_id: str) -> tuple[str | None, str]:
        """Equipa una reliquia activa (devuelve la anterior si se reemplaza) o una pasiva acumulable."""
        from src.entities.relics import RELIC_CATALOG

        cfg = RELIC_CATALOG.get(relic_id)
        if not cfg:
            return None, "Reliquia desconocida"

        if cfg["kind"] == "active":
            old = self.active_relic_id
            if old == relic_id:
                return None, f"Ya llevas equipada {cfg['name']}"
            self.active_relic_id = relic_id
            self.active_relic_cooldown = float(cfg["cooldown"])
            self.active_relic_timer = 0.0
            return old, f"P{self.player_id} equipó {cfg['name']}!"

        # Reliquia Pasiva
        if relic_id in self.passive_relics:
            return None, f"Ya posees {cfg['name']}"
        self.passive_relics.append(relic_id)
        if relic_id == "botas_mercurio":
            self.move_speed = round(self.move_speed + 1.1, 2)
        return None, f"P{self.player_id} obtuvo {cfg['name']} (Pasiva)!"

    def can_use_active_relic(self) -> bool:
        return self.is_alive and self.active_relic_id is not None and self.active_relic_timer <= 0.0

    def reset_active_relic_cooldown(self):
        cd = self.active_relic_cooldown
        if self.has_passive("botas_mercurio"):
            cd = max(1.2, round(cd * 0.82, 2))
        self.active_relic_timer = cd

    def get_orbit_orb_positions(self) -> list[tuple[float, float]]:
        """Devuelve las 2 posiciones de los orbes solares cuando lleva Corona de Órbita."""
        if not self.is_alive or not self.has_passive("corona_orbita"):
            return []
        r = 56.0
        return [
            (self.center_x + math.cos(self.orbit_angle) * r, self.center_y + math.sin(self.orbit_angle) * r),
            (self.center_x + math.cos(self.orbit_angle + math.pi) * r, self.center_y + math.sin(self.orbit_angle + math.pi) * r),
        ]

    def reset_stage_potion_limit(self):
        self.potions_bought_this_stage = 0

    def add_gold(self, amount: int):
        if amount > 0:
            self.gold += amount

    def get_upgrade_level(self, upgrade_id: str) -> int:
        return self.upgrade_levels.get(upgrade_id, 0)

    def get_upgrade_cost(self, upgrade_cfg: dict) -> int | None:
        if upgrade_cfg["id"] == "heal":
            if self.potions >= MAX_POTIONS or self.potions_bought_this_stage >= MAX_POTIONS_PER_STAGE:
                return None
            return upgrade_cfg["costs"][0]
        if upgrade_cfg.get("repeatable", False):
            return upgrade_cfg["costs"][0]
        level = self.get_upgrade_level(upgrade_cfg["id"])
        costs = upgrade_cfg["costs"]
        if level >= len(costs):
            return None
        return costs[level]

    def buy_upgrade(self, upgrade_cfg: dict, all_players=None) -> tuple[bool, str]:
        up_id = upgrade_cfg["id"]
        if up_id == "heal":
            if self.potions >= MAX_POTIONS:
                return False, f"Inventario lleno (máx. {MAX_POTIONS} pociones)"
            if self.potions_bought_this_stage >= MAX_POTIONS_PER_STAGE:
                return False, f"Límite de {MAX_POTIONS_PER_STAGE} pociones por nivel alcanzado"
            cost = upgrade_cfg["costs"][0]
            if self.gold < cost:
                return False, f"Necesitas {cost} oro (tienes {self.gold})"
            self.gold -= cost
            self.potions += 1
            self.potions_bought_this_stage += 1
            return True, f"P{self.player_id}: +1 Poción guardada ({self.potions}/{MAX_POTIONS})"

        cost = self.get_upgrade_cost(upgrade_cfg)
        if cost is None:
            return False, "Mejora al nivel máximo"
        if self.gold < cost:
            return False, f"Necesitas {cost} oro (tienes {self.gold})"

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

    def use_potion(self, all_players=None) -> tuple[bool, str, object]:
        """Usa 1 poción del inventario cuando el jugador quiera."""
        if not self.is_alive:
            return False, "No puedes usar poción caído", None
        if self.potions <= 0:
            return False, "No tienes pociones", None

        if self.hp < self.max_hp:
            self.potions -= 1
            before = self.hp
            self.heal(POTION_HEAL_AMOUNT)
            healed = self.hp - before
            return True, f"+{healed} HP", self

        fallen = [p for p in (all_players or []) if not p.is_alive]
        if fallen:
            ally = fallen[0]
            self.potions -= 1
            ally.hp = max(1, int(ally.max_hp * 0.5))
            ally.alpha = 255
            return True, f"¡P{ally.player_id} REVIVIDO!", ally

        return False, "Vida ya al máximo", None

    def set_movement(self, dx: float, dy: float):
        if not self.is_alive:
            self.change_x = 0
            self.change_y = 0
            return

        if self.stampede_timer > 0:
            self.change_x = self.stampede_vx
            self.change_y = self.stampede_vy
            return

        if dx != 0 or dy != 0:
            length = math.hypot(dx, dy)
            nx, ny = dx / length, dy / length
            self.change_x = nx * self.move_speed
            self.change_y = ny * self.move_speed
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

    def take_damage(self, amount: int, source: str = "normal") -> int:
        self.was_last_hit_blocked = False
        if not self.is_alive:
            return 0

        # Escudo Rúnico, Embestida de Estampida o Parry del Espejo: bloquean ataques normales, NUNCA instakills
        if (self.is_shield_blocking or self.stampede_timer > 0 or self.parry_timer > 0) and source not in ("crusher", "instakill"):
            self.was_last_hit_blocked = True
            return 0

        if self.invuln_timer > 0 and source not in ("crusher", "instakill"):
            return 0

        # Pasiva del Caballero de la Muerte: reduce daño recibido en un 40% (no aplica a instakill)
        if self.element == "caballero" and source not in ("crusher", "instakill"):
            amount = max(1, int(amount * 0.6))
        self.hp = max(0, self.hp - amount)
        self.invuln_timer = 0.8
        self.trigger_hit_flash()
        if amount > 0 and self.has_passive("anillo_ceniza") and source not in ("crusher", "instakill"):
            self.pending_ash_ring_blast = True
        if not self.is_alive:
            self.alpha = 80
        return amount

    def heal(self, amount: int):
        if not self.is_alive:
            self.hp = int(self.max_hp * 0.3)
            self.alpha = 255
        else:
            self.hp = min(self.max_hp, self.hp + amount)

    def update_timers(self, delta_time: float):
        if self.cooldown_timer > 0:
            self.cooldown_timer -= delta_time
        if self.special_timer > 0:
            self.special_timer -= delta_time
        if self.active_relic_timer > 0:
            self.active_relic_timer = max(0.0, self.active_relic_timer - delta_time)
        if self.invuln_timer > 0:
            self.invuln_timer -= delta_time
        if self.shield_active_timer > 0:
            self.shield_active_timer = max(0.0, self.shield_active_timer - delta_time)
            self.shield_pulse += delta_time
        if self.stampede_timer > 0:
            self.stampede_timer = max(0.0, self.stampede_timer - delta_time)
        if self.parry_timer > 0:
            self.parry_timer = max(0.0, self.parry_timer - delta_time)
        if self.has_passive("corona_orbita"):
            self.orbit_angle = (self.orbit_angle + delta_time * 3.8) % math.tau
            for eid in list(self.orbit_hit_cooldowns.keys()):
                self.orbit_hit_cooldowns[eid] -= delta_time
                if self.orbit_hit_cooldowns[eid] <= 0:
                    del self.orbit_hit_cooldowns[eid]
        if self.block_feedback_cooldown > 0:
            self.block_feedback_cooldown = max(0.0, self.block_feedback_cooldown - delta_time)
        self.update_animation(delta_time)

    def draw_hp_bar(self):
        # Aura de Dash de Estampida (Sombrero de la Estampida)
        if self.stampede_timer > 0:
            arcade.draw_circle_filled(self.center_x, self.center_y, 34, (255, 165, 45, 70))
            arcade.draw_circle_outline(self.center_x, self.center_y, 36, (255, 225, 110, 240), 3.0)

        # Halo de Parry Prismático (Espejo de Aporía)
        if self.parry_timer > 0:
            arcade.draw_circle_filled(self.center_x, self.center_y, 36, (235, 130, 255, 65))
            arcade.draw_circle_outline(self.center_x, self.center_y, 36, (255, 240, 255, 245), 3.2)

        # Orbes solares orbitantes (Corona de Órbita)
        for ox, oy in self.get_orbit_orb_positions():
            arcade.draw_circle_filled(ox, oy, 9.5, (255, 185, 45, 180))
            arcade.draw_circle_filled(ox, oy, 5.5, (255, 250, 195, 255))
            arcade.draw_circle_outline(ox, oy, 10.5, (255, 225, 95, 230), 1.8)

        # Barrera visual del Escudo Rúnico cuando Jock activa su especial
        if self.is_shield_blocking:
            pulse = 2.5 * math.sin(self.shield_pulse * 9.0)
            rad = 32 + pulse
            arcade.draw_circle_filled(self.center_x, self.center_y, rad, (75, 195, 255, 58))
            arcade.draw_circle_outline(self.center_x, self.center_y, rad, (140, 235, 255, 235), 3)
            # Runas giratorias en el borde del escudo
            for i in range(4):
                ang = self.shield_pulse * 3.5 + i * (math.pi / 2)
                rx = self.center_x + math.cos(ang) * rad
                ry = self.center_y + math.sin(ang) * rad
                arcade.draw_circle_filled(rx, ry, 3.5, arcade.color.GOLD)

        bar_width = 40
        bar_height = 6
        left = self.center_x - bar_width / 2
        bottom = self.top + 8
        hp_ratio = max(0, self.hp / max(1, self.max_hp))

        arcade.draw_lbwh_rectangle_filled(left, bottom, bar_width, bar_height, arcade.color.DARK_RED)
        bar_col = arcade.color.GOLD if self.is_shield_blocking else arcade.color.CYAN
        arcade.draw_lbwh_rectangle_filled(left, bottom, bar_width * hp_ratio, bar_height, bar_col)

        # Indicadores de pociones (frasquitos rojos) justo a la derecha de la barra de vida del personaje
        for i in range(self.potions):
            px = left + bar_width + 6 + i * 7
            py = bottom + 3
            arcade.draw_circle_filled(px, py, 3.0, arcade.color.CRIMSON)
            arcade.draw_circle_outline(px, py, 3.0, arcade.color.WHITE, 1)

        self.label.x = self.center_x
        self.label.y = self.top + 18
        self.label.draw()
