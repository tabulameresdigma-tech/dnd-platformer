import math
import random
import arcade
from PIL import Image, ImageDraw
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, get_stage_scaling
from src.graphics.animation import AnimatedSprite
from src.audio import audio

_BOSS_ASSET_CACHE: dict[str, arcade.Texture] = {}


def _get_tentacle_texture(can_cast: bool) -> arcade.Texture:
    key = "tentacle_caster" if can_cast else "tentacle_melee"
    if key in _BOSS_ASSET_CACHE:
        return _BOSS_ASSET_CACHE[key]

    img = Image.new("RGBA", (40, 56), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Sombra / grieta del piso
    d.ellipse((4, 42, 36, 54), fill=(18, 12, 28, 220), outline=(90, 60, 140, 200), width=1)

    body = (94, 52, 168, 255) if can_cast else (38, 118, 210, 255)
    highlight = (176, 110, 245, 255) if can_cast else (110, 195, 255, 255)
    outline = (22, 18, 34, 255)

    # Cuerpo curvado del tentáculo
    d.polygon(
        [(11, 48), (9, 30), (15, 14), (22, 6), (28, 12), (25, 28), (29, 48)],
        fill=body,
        outline=outline,
    )
    # Ventosas / runas brillantes
    d.ellipse((15, 34, 21, 40), fill=highlight)
    d.ellipse((16, 23, 22, 29), fill=highlight)
    if can_cast:
        # Ojo/gema arcana en la punta (indica que lanza hechizos)
        d.ellipse((16, 9, 25, 18), fill=(255, 90, 220, 255), outline=(255, 240, 255, 255), width=1)
    else:
        d.ellipse((18, 11, 24, 17), fill=(195, 240, 255, 255))

    tex = arcade.Texture(name=key, image=img)
    _BOSS_ASSET_CACHE[key] = tex
    return tex


def _get_tentacle_spell_texture() -> arcade.Texture:
    key = "tentacle_spell"
    if key in _BOSS_ASSET_CACHE:
        return _BOSS_ASSET_CACHE[key]

    img = Image.new("RGBA", (22, 22), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((1, 1, 21, 21), fill=(190, 50, 240, 110))
    d.ellipse((4, 4, 18, 18), fill=(225, 70, 255, 235))
    d.ellipse((7, 7, 15, 15), fill=(255, 240, 255, 255))

    tex = arcade.Texture(name=key, image=img)
    _BOSS_ASSET_CACHE[key] = tex
    return tex


def _get_big_portal_texture() -> arcade.Texture:
    key = "boss_exit_portal"
    if key in _BOSS_ASSET_CACHE:
        return _BOSS_ASSET_CACHE[key]

    img = Image.new("RGBA", (116, 62), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Marco de piedra y oro (Puerta Grande de descenso)
    d.rounded_rectangle((4, 4, 112, 58), radius=14, fill=(44, 34, 58, 255), outline=(240, 196, 68, 255), width=4)
    # Arco interior luminoso
    d.rounded_rectangle((14, 12, 102, 54), radius=10, fill=(32, 96, 130, 245), outline=(120, 235, 255, 255), width=2)
    d.ellipse((28, 16, 88, 50), fill=(95, 225, 255, 175))
    d.ellipse((44, 22, 72, 44), fill=(245, 255, 255, 220))
    # Runas doradas en pilares
    for ry in (18, 30, 42):
        d.rectangle((7, ry, 11, ry + 5), fill=(255, 218, 95, 255))
        d.rectangle((105, ry, 109, ry + 5), fill=(255, 218, 95, 255))

    tex = arcade.Texture(name=key, image=img)
    _BOSS_ASSET_CACHE[key] = tex
    return tex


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


class TentacleSpell(arcade.Sprite):
    """Hechizo lanzado por los tentáculos a partir del Nivel 2."""
    def __init__(self, x: float, y: float, target_x: float, target_y: float, speed: float = 3.5, damage: int = 14):
        super().__init__(_get_tentacle_spell_texture())
        self.center_x = x
        self.center_y = y
        self.damage = damage

        angle = math.atan2(target_y - y, target_x - x)
        self.change_x = math.cos(angle) * speed
        self.change_y = math.sin(angle) * speed

    def update(self, delta_time: float = 1 / 60):
        self.center_x += self.change_x
        self.center_y += self.change_y


class BossTentacle(arcade.Sprite):
    """Tentáculo del piso que golpea de cerca, escala por nivel y lanza hechizos desde el Nivel 2."""
    def __init__(
        self,
        x: float,
        y: float,
        hp: int = 38,
        damage: int = 15,
        can_cast: bool = False,
        spell_interval: float = 3.0,
        spell_damage: int = 12,
        spell_speed: float = 3.4,
    ):
        super().__init__(_get_tentacle_texture(can_cast))
        self.center_x = x
        self.center_y = y
        self.max_hp = hp
        self.hp = hp
        self.damage = damage
        self.damage_radius = 46

        self.can_cast = can_cast
        self.spell_interval = spell_interval
        self.spell_timer = random.uniform(spell_interval * 0.45, spell_interval)
        self.spell_damage = spell_damage
        self.spell_speed = spell_speed

        self.anim_time = random.uniform(0.0, 6.0)
        self.melee_flash = 0.0
        self.hit_flash = 0.0

    @property
    def is_charging_spell(self) -> bool:
        return self.can_cast and 0 < self.spell_timer <= 0.5

    def apply_element_hit(self, element: str, base_damage: int) -> bool:
        self.hp -= base_damage
        self.hit_flash = 0.12
        return self.hp <= 0

    def update_tentacle(self, delta_time: float, players: arcade.SpriteList, spell_list: arcade.SpriteList, vfx=None):
        self.anim_time += delta_time
        self.angle = math.sin(self.anim_time * 4.5) * 6.0

        if self.melee_flash > 0:
            self.melee_flash = max(0.0, self.melee_flash - delta_time)
        if self.hit_flash > 0:
            self.hit_flash = max(0.0, self.hit_flash - delta_time)

        if self.hit_flash > 0:
            self.color = (255, 145, 145, 255)
        elif self.is_charging_spell:
            self.color = (255, 180, 255, 255)
        else:
            self.color = (255, 255, 255, 255)

        # 1) Golpe cuerpo a cuerpo si un jugador se acerca mucho
        for p in players:
            if not p.is_alive:
                continue
            dist = math.hypot(p.center_x - self.center_x, p.center_y - self.center_y)
            if dist <= self.damage_radius:
                dmg = p.take_damage(self.damage)
                if dmg > 0:
                    self.melee_flash = 0.22
                    audio.play_sfx("player_hit", volume=0.55)
                    if vfx:
                        vfx.burst(p.center_x, p.center_y, arcade.color.DODGER_BLUE, count=10, speed=130)
                        vfx.spawn_text(f"-{dmg}", p.center_x, p.top + 10, arcade.color.RED_ORANGE, 13)
                        vfx.add_shake(4.5, 0.16)

        # 2) Lanzar hechizos a partir del Nivel 2
        if self.can_cast:
            self.spell_timer -= delta_time
            if self.spell_timer <= 0:
                self.spell_timer = self.spell_interval
                alive = [p for p in players if p.is_alive]
                if alive:
                    target = min(alive, key=lambda p: math.hypot(p.center_x - self.center_x, p.center_y - self.center_y))
                    bolt = TentacleSpell(
                        self.center_x,
                        self.center_y + 12,
                        target.center_x,
                        target.center_y,
                        speed=self.spell_speed,
                        damage=self.spell_damage,
                    )
                    spell_list.append(bolt)
                    audio.play_sfx("spell", volume=0.3)
                    if vfx:
                        vfx.burst(self.center_x, self.center_y + 12, arcade.color.MAGENTA, count=5, speed=85, size=8, lifetime=0.22)

    def draw_hp_bar(self):
        # Anillo sutil de peligro cuerpo a cuerpo
        ring_color = (255, 80, 90, 175) if self.melee_flash > 0 else (90, 140, 230, 65)
        arcade.draw_circle_outline(self.center_x, self.center_y - 4, self.damage_radius, ring_color, 1.5)

        if self.is_charging_spell:
            arcade.draw_circle_outline(self.center_x, self.center_y + 14, 14, arcade.color.MAGENTA, 2)

        bar_w = 32
        left = self.center_x - bar_w / 2
        bottom = self.top + 4
        ratio = max(0, self.hp / max(1, self.max_hp))
        arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w, 4, arcade.color.DARK_RED)
        arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w * ratio, 4, arcade.color.MAGENTA if self.can_cast else arcade.color.CYAN)


class BossExitPortal(arcade.Sprite):
    """Puerta grande detrás del jefe que se abre al derrotarlo para bajar al siguiente nivel."""
    def __init__(self, next_stage: int):
        super().__init__(_get_big_portal_texture())
        self.center_x = SCREEN_WIDTH / 2
        self.center_y = SCREEN_HEIGHT - 56
        self.next_stage = next_stage
        self.interact_radius = 68
        self.anim_time = 0.0

        self.label = arcade.Text(
            f"PUERTA AL NIVEL {next_stage}",
            self.center_x,
            self.bottom - 16,
            arcade.color.GOLD,
            11,
            anchor_x="center",
            bold=True,
        )
        self.count_label = arcade.Text(
            "",
            self.center_x,
            self.bottom - 32,
            arcade.color.CYAN,
            10,
            anchor_x="center",
            bold=True,
        )

    def count_players_inside(self, players: arcade.SpriteList) -> tuple[int, int]:
        alive = [p for p in players if p.is_alive]
        if not alive:
            return 0, 0
        inside = sum(
            1 for p in alive
            if math.hypot(p.center_x - self.center_x, p.center_y - self.center_y) <= self.interact_radius
        )
        return inside, len(alive)

    def all_players_inside(self, players: arcade.SpriteList) -> bool:
        inside, total = self.count_players_inside(players)
        return total > 0 and inside == total

    def update_portal(self, delta_time: float):
        self.anim_time += delta_time

    def draw_overlay(self, players: arcade.SpriteList):
        pulse = 4.0 * math.sin(self.anim_time * 5.0)
        arcade.draw_circle_outline(self.center_x, self.center_y, self.interact_radius + pulse, (120, 235, 255, 140), 2)
        self.label.draw()
        inside, total = self.count_players_inside(players)
        if total > 1:
            self.count_label.text = f"Todos al portal: {inside}/{total}"
        else:
            self.count_label.text = "Entra al portal para descender"
        self.count_label.draw()


class ExplosionZone:
    """Círculo rojo que avisa 2 segundos y luego explota."""
    def __init__(self, x: float, y: float, radius: float = 52, damage: int = 30):
        self.x = x
        self.y = y
        self.radius = radius
        self.warning_timer = 2.0
        self.flash_timer = 0.25
        self.exploded = False
        self.finished = False
        self.damage = damage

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
            progress = 1.0 - (self.warning_timer / 2.0)
            arcade.draw_circle_outline(self.x, self.y, self.radius, arcade.color.RED, 3)
            arcade.draw_circle_filled(self.x, self.y, self.radius * progress, (180, 20, 20, 110))
        else:
            arcade.draw_circle_filled(self.x, self.y, self.radius, (255, 80, 20, 200))


class LevelBoss(AnimatedSprite):
    """Jefe final de cada nivel de la Tumba de Tabula."""
    def __init__(self, stage: int = 1, hp_scale: float = 1.0):
        super().__init__(
            sprite_dir="assets/sprites/boss",
            display_size=128,
            hitbox_size=96,
            fallback_color=arcade.color.GOLD,
        )
        self.stage = stage
        self.center_x = SCREEN_WIDTH / 2
        self.center_y = SCREEN_HEIGHT - 132
        scaled_hp = max(450, int(round(650 * hp_scale)))
        self.max_hp = scaled_hp
        self.hp = scaled_hp
        self.last_damage_taken = 0
        self.last_reaction_triggered = ""

        self.status: str | None = None
        self.status_timer = 0.0
        self.burn_tick = 0.0
        self.reaction_text = ""
        self.reaction_timer = 0.0
        self.status_label = arcade.Text("", 0, 0, arcade.color.WHITE, 12, anchor_x="center", bold=True)
        self.boss_title_label = arcade.Text(
            f"JEFE DEL NIVEL {stage} — GUARDIÁN DE TABULA",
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

    def draw_hp_bar(self, is_shielded: bool = False):
        bar_w = 380
        bar_h = 15
        left = SCREEN_WIDTH / 2 - bar_w / 2
        bottom = 14
        ratio = max(0, self.hp / max(1, self.max_hp))

        arcade.draw_lbwh_rectangle_filled(left - 6, bottom - 4, bar_w + 12, bar_h + 26, (16, 12, 22, 200))
        arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w, bar_h, arcade.color.DARK_RED)
        bar_color = arcade.color.DEEP_SKY_BLUE if is_shielded else arcade.color.GOLD
        arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w * ratio, bar_h, bar_color)
        arcade.draw_lbwh_rectangle_outline(left, bottom, bar_w, bar_h, arcade.color.CYAN if is_shielded else arcade.color.WHITE, 2)
        self.boss_title_label.draw()

        text = self.reaction_text if self.reaction_timer > 0 else (f"[{self.status.upper()}]" if self.status else "")
        if text:
            self.status_label.text = text
            self.status_label.x = self.center_x
            self.status_label.y = self.bottom - 20
            self.status_label.draw()


class BossEncounter:
    """Coordina las mecánicas del Jefe Final: escudo por tentáculos, rayo global, explosiones y tentáculos con hechizos."""
    def __init__(self, stage: int = 1, num_players: int = 1, hp_scale: float | None = None):
        self.stage = max(1, stage)
        self.scaling = get_stage_scaling(self.stage, num_players)
        boss_hp_scale = hp_scale if hp_scale is not None else self.scaling["boss_hp_scale"]

        self.boss = LevelBoss(stage=self.stage, hp_scale=boss_hp_scale)
        self.boss_list = arcade.SpriteList()
        self.boss_list.append(self.boss)

        self.tentacle_list = arcade.SpriteList()
        self.tentacle_spell_list = arcade.SpriteList()
        self.safe_zones = arcade.SpriteList()
        self.explosions: list[ExplosionZone] = []

        # 3 zonas seguras verdes que desaparecen progresivamente
        zone_positions = [(240, 245, 38.0), (480, 245, 54.0), (720, 245, 70.0)]
        for x, y, life in zone_positions:
            self.safe_zones.append(SafeZoneBlock(x, y, life))

        # Oleadas de tentáculos: el jefe es invulnerable mientras quede al menos 1 tentáculo vivo
        self.vulnerable_duration = 8.0
        self.vulnerable_timer = 0.0
        self._was_shielded = False
        self.shield_pulse = 0.0
        self.pending_banner: tuple[str, tuple] | None = None

        self.ray_damage = int(round(30 * self.scaling["boss_damage_scale"]))
        self.explosion_damage = int(round(30 * self.scaling["boss_damage_scale"]))
        self.ray_interval = max(3.6, 5.2 - 0.25 * (self.stage - 1))
        self.ray_timer = self.ray_interval
        self.ray_warning_time = 1.5
        self.ray_flash_timer = 0.0
        self.explosion_timer = 3.5

        self.ray_warning_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            72,
            arcade.color.YELLOW,
            14,
            anchor_x="center",
            bold=True,
        )
        self.shield_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            self.boss.bottom - 18,
            arcade.color.CYAN,
            11,
            anchor_x="center",
            bold=True,
        )

        # Invocar la primera oleada de tentáculos desde el inicio
        self.spawn_tentacle_wave()

    @property
    def is_defeated(self) -> bool:
        return self.boss.hp <= 0

    @property
    def is_shielded(self) -> bool:
        return len(self.tentacle_list) > 0

    def pop_banner(self) -> tuple[str, tuple] | None:
        b = self.pending_banner
        self.pending_banner = None
        return b

    def spawn_tentacle_wave(self, vfx=None):
        count = self.scaling["tentacle_count"]
        positions = []
        for _ in range(count):
            for _attempt in range(25):
                tx = random.randint(120, SCREEN_WIDTH - 120)
                ty = random.randint(110, 315)
                if all(math.hypot(tx - px, ty - py) >= 75 for px, py in positions):
                    positions.append((tx, ty))
                    break
            else:
                positions.append((random.randint(120, SCREEN_WIDTH - 120), random.randint(110, 315)))

        for tx, ty in positions:
            tent = BossTentacle(
                tx,
                ty,
                hp=self.scaling["tentacle_hp"],
                damage=self.scaling["tentacle_damage"],
                can_cast=self.scaling["tentacle_casts_spells"],
                spell_interval=self.scaling["tentacle_spell_interval"],
                spell_damage=self.scaling["tentacle_spell_damage"],
                spell_speed=self.scaling["tentacle_spell_speed"],
            )
            self.tentacle_list.append(tent)
            if vfx:
                vfx.ring_burst(tx, ty, arcade.color.MAGENTA if tent.can_cast else arcade.color.DODGER_BLUE, count=10, speed=110, size=10, lifetime=0.32)

        self._was_shielded = True
        self.vulnerable_timer = 0.0

    def try_damage_boss(self, element: str, base_damage: int) -> tuple[bool, int, bool]:
        """Intenta dañar al jefe. Devuelve (murió, daño_real, bloqueado_por_escudo)."""
        if self.is_shielded:
            return False, 0, True
        died = self.boss.apply_element_hit(element, base_damage)
        return died, self.boss.last_damage_taken, False

    def update(self, delta_time: float, players: arcade.SpriteList, wall_list: arcade.SpriteList = None, vfx=None):
        if self.is_defeated:
            return

        self.shield_pulse += delta_time

        # Verificar transición de escudo roto -> fase vulnerable
        if self._was_shielded and not self.is_shielded:
            self._was_shielded = False
            self.vulnerable_timer = self.vulnerable_duration
            audio.play_sfx("reaction", volume=0.65)
            if vfx:
                vfx.ring_burst(self.boss.center_x, self.boss.center_y, arcade.color.CYAN, count=24, speed=220, size=16)
                vfx.add_shake(7.0, 0.25)
            self.pending_banner = ("¡ESCUDO ROTO! ¡Ataca al Jefe ahora!", arcade.color.GOLD)

        # Ventana vulnerable antes de invocar nueva oleada de tentáculos
        if not self.is_shielded:
            self.vulnerable_timer -= delta_time
            if self.vulnerable_timer <= 0:
                audio.play_sfx("special", volume=0.55)
                self.spawn_tentacle_wave(vfx=vfx)
                self.pending_banner = (
                    f"¡Nuevos tentáculos! Destruye los {len(self.tentacle_list)} para romper el escudo",
                    arcade.color.CYAN,
                )

        # Quemadura solo hace daño si el jefe no tiene escudo activo
        if not self.is_shielded:
            if self.boss.update_status(delta_time):
                self.boss.remove_from_sprite_lists()
                return
        else:
            self.boss.update_animation(delta_time)

        # 1) Desaparición progresiva de zonas seguras
        for zone in list(self.safe_zones):
            zone.lifetime -= delta_time
            if zone.lifetime <= 5.0:
                zone.color = arcade.color.YELLOW_GREEN
            if zone.lifetime <= 0:
                zone.remove_from_sprite_lists()

        # 2) Rayo global periódico
        if self.ray_flash_timer > 0:
            self.ray_flash_timer -= delta_time

        self.ray_timer -= delta_time
        if self.ray_timer <= 0:
            self.ray_timer = self.ray_interval
            self.ray_flash_timer = 0.35
            audio.play_sfx("boss_ray", volume=0.6)
            if vfx:
                vfx.add_shake(10.0, 0.32)
            for p in players:
                if not p.is_alive:
                    continue
                is_safe = any(z.covers_player(p) for z in self.safe_zones)
                if not is_safe:
                    dmg = p.take_damage(self.ray_damage)
                    if dmg > 0:
                        audio.play_sfx("player_hit")
                        if vfx:
                            vfx.spawn_text(f"-{dmg}", p.center_x, p.top + 10, arcade.color.RED_ORANGE, 14)

        # 3) Actualizar tentáculos (golpe melee + hechizos desde Nivel 2)
        for tent in list(self.tentacle_list):
            tent.update_tentacle(delta_time, players, self.tentacle_spell_list, vfx=vfx)

        # Actualizar hechizos de tentáculos y sus colisiones
        self.tentacle_spell_list.update(delta_time)
        for bolt in list(self.tentacle_spell_list):
            hit_wall = wall_list is not None and arcade.check_for_collision_with_list(bolt, wall_list)
            if (
                hit_wall
                or bolt.center_x < 0
                or bolt.center_x > SCREEN_WIDTH
                or bolt.center_y < 0
                or bolt.center_y > SCREEN_HEIGHT
            ):
                bolt.remove_from_sprite_lists()
                continue
            for p in players:
                if p.is_alive and arcade.check_for_collision(bolt, p):
                    dmg = p.take_damage(bolt.damage)
                    if dmg > 0:
                        audio.play_sfx("player_hit")
                        if vfx:
                            vfx.burst(p.center_x, p.center_y, arcade.color.MAGENTA, count=8, speed=115)
                            vfx.spawn_text(f"-{dmg}", p.center_x, p.top + 10, arcade.color.MAGENTA, 13)
                            vfx.add_shake(4.0, 0.14)
                    bolt.remove_from_sprite_lists()
                    break

        # 4) Zonas rojas de explosión
        self.explosion_timer -= delta_time
        if self.explosion_timer <= 0:
            self.explosion_timer = max(2.4, 3.8 - 0.2 * (self.stage - 1))
            if len(self.safe_zones) > 0 and random.random() < 0.75:
                target_zone = random.choice(list(self.safe_zones))
                ex = target_zone.center_x + random.randint(-25, 25)
                ey = target_zone.bottom - random.randint(45, 95)
            else:
                ex = random.randint(130, SCREEN_WIDTH - 130)
                ey = random.randint(100, 240)
            self.explosions.append(ExplosionZone(ex, ey, damage=self.explosion_damage))

        for exp in list(self.explosions):
            exp.update(delta_time, players, vfx=vfx)
            if exp.finished:
                self.explosions.remove(exp)

    def draw(self):
        for exp in self.explosions:
            exp.draw()

        if 0 < self.ray_timer <= self.ray_warning_time:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (180, 0, 0, 45))
            self.ray_warning_label.text = f"¡RAYO EN {self.ray_timer:.1f}s! ¡CUBRIRSE DETRÁS DEL VERDE!"
            self.ray_warning_label.draw()
        elif self.ray_flash_timer > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (255, 40, 40, 120))

        self.safe_zones.draw()
        self.tentacle_list.draw()
        for tent in self.tentacle_list:
            tent.draw_hp_bar()
        self.tentacle_spell_list.draw()

        if not self.is_defeated:
            self.boss_list.draw()
            if self.is_shielded:
                radius = 74 + 3.5 * math.sin(self.shield_pulse * 5.0)
                arcade.draw_circle_filled(self.boss.center_x, self.boss.center_y, radius, (45, 165, 255, 48))
                arcade.draw_circle_outline(self.boss.center_x, self.boss.center_y, radius, (110, 230, 255, 230), 3)
                self.shield_label.text = f"ESCUDO ACTIVO — Destruye tentáculos ({len(self.tentacle_list)})"
                self.shield_label.color = arcade.color.CYAN
                self.shield_label.draw()
            else:
                self.shield_label.text = f"¡VULNERABLE! ({self.vulnerable_timer:.1f}s)"
                self.shield_label.color = arcade.color.GOLD
                self.shield_label.draw()
            self.boss.draw_hp_bar(is_shielded=self.is_shielded)
