import math
import random
import arcade
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT
from src.graphics.animation import AnimatedSprite
from src.audio import audio


class SafeZoneBlock(arcade.SpriteSolidColor):
    """Cuadro verde de cobertura que desaparece tras un tiempo."""
    def __init__(self, x: float, y: float, lifetime: float):
        super().__init__(width=96, height=28, color=arcade.color.FOREST_GREEN)
        self.center_x = x
        self.center_y = y
        self.lifetime = lifetime

    def covers_player(self, player) -> bool:
        """Devuelve True si el jugador está escondido detrás (debajo) de este bloque."""
        in_x = (self.left - 10) <= player.center_x <= (self.right + 10)
        behind_y = player.center_y < self.bottom
        return in_x and behind_y


class BossTentacle(arcade.SpriteSolidColor):
    """Tentáculo azul con poca vida que daña al acercarse."""
    def __init__(self, x: float, y: float):
        super().__init__(width=22, height=44, color=arcade.color.DODGER_BLUE)
        self.center_x = x
        self.center_y = y
        self.max_hp = 35
        self.hp = 35
        self.damage = 15
        self.damage_radius = 42

    def apply_element_hit(self, element: str, base_damage: int) -> bool:
        self.hp -= base_damage
        return self.hp <= 0

    def draw_hp_bar(self):
        bar_w = 26
        left = self.center_x - bar_w / 2
        bottom = self.top + 4
        ratio = max(0, self.hp / self.max_hp)
        arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w, 4, arcade.color.DARK_RED)
        arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w * ratio, 4, arcade.color.CYAN)


class ExplosionZone:
    """Círculo rojo que avisa 2 segundos y luego explota."""
    def __init__(self, x: float, y: float, radius: float = 52):
        self.x = x
        self.y = y
        self.radius = radius
        self.warning_timer = 2.0
        self.flash_timer = 0.25
        self.exploded = False
        self.finished = False
        self.damage = 30

    def update(self, delta_time: float, players: arcade.SpriteList, vfx=None):
        if not self.exploded:
            self.warning_timer -= delta_time
            if self.warning_timer <= 0:
                self.exploded = True
                audio.play_sfx("explosion", volume=0.55)
                if vfx:
                    vfx.burst(self.x, self.y, arcade.color.ORANGE_RED, count=18, speed=180, size=16, lifetime=0.4)
                    vfx.add_shake(7.0, 0.24)
                for p in players:
                    if p.is_alive and math.hypot(p.center_x - self.x, p.center_y - self.y) <= self.radius:
                        dmg = p.take_damage(self.damage)
                        if dmg > 0:
                            audio.play_sfx("player_hit")
                            if vfx:
                                vfx.spawn_text(f"-{dmg}", p.center_x, p.top + 10, arcade.color.RED_ORANGE, 13)
        else:
            self.flash_timer -= delta_time
            if self.flash_timer <= 0:
                self.finished = True

    def draw(self):
        if not self.exploded:
            # Círculo de aviso que se va llenando
            progress = 1.0 - (self.warning_timer / 2.0)
            arcade.draw_circle_outline(self.x, self.y, self.radius, arcade.color.RED, 3)
            arcade.draw_circle_filled(self.x, self.y, self.radius * progress, (180, 20, 20, 110))
        else:
            # Destello de explosión
            arcade.draw_circle_filled(self.x, self.y, self.radius, (255, 80, 20, 200))


class LevelBoss(AnimatedSprite):
    """Jefe final de la mazmorra en la parte superior de la sala."""
    def __init__(self, hp_scale: float = 1.0):
        super().__init__(
            sprite_dir="assets/sprites/boss",
            display_size=128,
            hitbox_size=96,
            fallback_color=arcade.color.GOLD,
        )
        self.center_x = SCREEN_WIDTH / 2
        self.center_y = SCREEN_HEIGHT - 115
        scaled_hp = max(450, int(round(650 * hp_scale)))
        self.max_hp = scaled_hp
        self.hp = scaled_hp
        self.last_damage_taken = 0
        self.last_reaction_triggered = ""

        # Soporte para estados y combos elementales
        self.status: str | None = None
        self.status_timer = 0.0
        self.burn_tick = 0.0
        self.reaction_text = ""
        self.reaction_timer = 0.0
        self.status_label = arcade.Text("", 0, 0, arcade.color.WHITE, 12, anchor_x="center", bold=True)
        self.boss_title_label = arcade.Text(
            "JEFE FINAL — SEÑOR DEL ABISMO",
            SCREEN_WIDTH / 2,
            34,
            arcade.color.GOLD,
            11,
            anchor_x="center",
            bold=True,
        )

    def apply_element_hit(self, element: str, base_damage: int) -> bool:
        final_damage = base_damage
        self.last_reaction_triggered = ""
        if self.status == "enredado" and element == "fuego":
            final_damage += 30
            self.status = "quemado"
            self.status_timer = 3.0
            self.last_reaction_triggered = "¡INCENDIO!"
            self._show_reaction("¡INCENDIO! +30")
        elif self.status == "maldito" and element == "rayo":
            final_damage *= 2
            self.status = None
            self.status_timer = 0.0
            self.last_reaction_triggered = "¡TORMENTA!"
            self._show_reaction("¡TORMENTA! x2")
        elif self.status == "quemado" and element == "oscuridad":
            final_damage += 25
            self.status = None
            self.status_timer = 0.0
            self.last_reaction_triggered = "¡ECLIPSE!"
            self._show_reaction("¡ECLIPSE! +25")
        else:
            if element == "naturaleza":
                self.status = "enredado"
                self.status_timer = 3.0
            elif element == "fuego":
                self.status = "quemado"
                self.status_timer = 3.0
            elif element == "oscuridad":
                self.status = "maldito"
                self.status_timer = 3.5

        self.last_damage_taken = final_damage
        self.hp = max(0, self.hp - final_damage)
        self.trigger_hit_flash()
        return self.hp <= 0

    def _show_reaction(self, text: str):
        self.reaction_text = text
        self.reaction_timer = 1.0

    def update_status(self, delta_time: float) -> bool:
        if self.reaction_timer > 0:
            self.reaction_timer -= delta_time
        if self.status_timer > 0:
            self.status_timer -= delta_time
            if self.status == "quemado":
                self.burn_tick += delta_time
                if self.burn_tick >= 0.5:
                    self.burn_tick = 0.0
                    self.hp = max(0, self.hp - 5)
                    if self.hp <= 0:
                        return True
            if self.status_timer <= 0:
                self.status = None
        self.update_animation(delta_time)
        return False

    def draw_hp_bar(self):
        # Barra grande de jefe en la parte inferior central (libre del HUD superior y minimapa)
        bar_w = 380
        bar_h = 15
        left = SCREEN_WIDTH / 2 - bar_w / 2
        bottom = 14
        ratio = max(0, self.hp / self.max_hp)

        arcade.draw_lbwh_rectangle_filled(left - 6, bottom - 4, bar_w + 12, bar_h + 26, (16, 12, 22, 200))
        arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w, bar_h, arcade.color.DARK_RED)
        arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w * ratio, bar_h, arcade.color.GOLD)
        arcade.draw_lbwh_rectangle_outline(left, bottom, bar_w, bar_h, arcade.color.WHITE, 2)
        self.boss_title_label.draw()

        text = self.reaction_text if self.reaction_timer > 0 else (f"[{self.status.upper()}]" if self.status else "")
        if text:
            self.status_label.text = text
            self.status_label.x = self.center_x
            self.status_label.y = self.bottom - 20
            self.status_label.draw()


class BossEncounter:
    """Coordina las 3 mecánicas de la sala del Jefe Final."""
    def __init__(self, hp_scale: float = 1.0):
        self.boss = LevelBoss(hp_scale=hp_scale)
        self.boss_list = arcade.SpriteList()
        self.boss_list.append(self.boss)

        self.tentacle_list = arcade.SpriteList()
        self.safe_zones = arcade.SpriteList()
        self.explosions: list[ExplosionZone] = []

        # 3 zonas seguras verdes que desaparecen progresivamente (35s, 50s, 65s)
        zone_positions = [(240, 265, 35.0), (480, 265, 50.0), (720, 265, 65.0)]
        for x, y, life in zone_positions:
            self.safe_zones.append(SafeZoneBlock(x, y, life))

        # Temporizadores de mecánicas
        self.ray_timer = 5.0          # Rayo cada 5 segundos
        self.ray_warning_time = 1.5   # 1.5s de aviso visual antes del impacto
        self.ray_flash_timer = 0.0

        self.tentacle_timer = 2.5
        self.explosion_timer = 3.5
        self.ray_warning_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            70,
            arcade.color.YELLOW,
            15,
            anchor_x="center",
            bold=True,
        )

    @property
    def is_defeated(self) -> bool:
        return self.boss.hp <= 0

    def update(self, delta_time: float, players: arcade.SpriteList, vfx=None):
        if self.is_defeated:
            return

        if self.boss.update_status(delta_time):
            self.boss.remove_from_sprite_lists()
            return

        # 1) Desaparición progresiva de zonas seguras
        for zone in list(self.safe_zones):
            zone.lifetime -= delta_time
            if zone.lifetime <= 5.0:
                zone.color = arcade.color.YELLOW_GREEN  # Aviso de que está por desaparecer
            if zone.lifetime <= 0:
                zone.remove_from_sprite_lists()

        # 2) Rayo cada 5 segundos
        if self.ray_flash_timer > 0:
            self.ray_flash_timer -= delta_time

        self.ray_timer -= delta_time
        if self.ray_timer <= 0:
            self.ray_timer = 5.0
            self.ray_flash_timer = 0.35
            audio.play_sfx("boss_ray", volume=0.6)
            if vfx:
                vfx.add_shake(10.0, 0.32)
            for p in players:
                if not p.is_alive:
                    continue
                is_safe = any(z.covers_player(p) for z in self.safe_zones)
                if not is_safe:
                    dmg = p.take_damage(30)
                    if dmg > 0:
                        audio.play_sfx("player_hit")
                        if vfx:
                            vfx.spawn_text(f"-{dmg}", p.center_x, p.top + 10, arcade.color.RED_ORANGE, 14)

        # 3) Aparición de tentáculos azules (máximo 8 en pantalla)
        self.tentacle_timer -= delta_time
        if self.tentacle_timer <= 0 and len(self.tentacle_list) < 8:
            self.tentacle_timer = 3.2
            tx = random.randint(110, SCREEN_WIDTH - 110)
            ty = random.randint(100, 340)
            self.tentacle_list.append(BossTentacle(tx, ty))

        # Daño de tentáculos si te acercas mucho
        for tent in self.tentacle_list:
            for p in players:
                if p.is_alive and math.hypot(p.center_x - tent.center_x, p.center_y - tent.center_y) <= tent.damage_radius:
                    dmg = p.take_damage(tent.damage)
                    if dmg > 0:
                        audio.play_sfx("player_hit")
                        if vfx:
                            vfx.spawn_text(f"-{dmg}", p.center_x, p.top + 10, arcade.color.RED_ORANGE, 12)

        # 4) Zonas rojas de explosión (2 segundos de aviso, mayormente detrás de zonas seguras)
        self.explosion_timer -= delta_time
        if self.explosion_timer <= 0:
            self.explosion_timer = 3.8
            if len(self.safe_zones) > 0 and random.random() < 0.75:
                target_zone = random.choice(list(self.safe_zones))
                ex = target_zone.center_x + random.randint(-25, 25)
                ey = target_zone.bottom - random.randint(45, 95)
            else:
                ex = random.randint(130, SCREEN_WIDTH - 130)
                ey = random.randint(100, 240)
            self.explosions.append(ExplosionZone(ex, ey))

        for exp in list(self.explosions):
            exp.update(delta_time, players, vfx=vfx)
            if exp.finished:
                self.explosions.remove(exp)

    def draw(self):
        # Explosiones en el suelo
        for exp in self.explosions:
            exp.draw()

        # Aviso visual del rayo (últimos 1.5s antes de caer)
        if 0 < self.ray_timer <= self.ray_warning_time:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (180, 0, 0, 45))
            self.ray_warning_label.text = f"¡RAYO EN {self.ray_timer:.1f}s! ¡CUBRIRSE DETRÁS DEL VERDE!"
            self.ray_warning_label.draw()
        elif self.ray_flash_timer > 0:
            # Descarga del rayo en todo el mapa
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (255, 40, 40, 120))

        self.safe_zones.draw()
        self.tentacle_list.draw()
        for tent in self.tentacle_list:
            tent.draw_hp_bar()

        if not self.is_defeated:
            self.boss_list.draw()
            self.boss.draw_hp_bar()