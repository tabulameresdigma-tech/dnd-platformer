import math
import random
import arcade
from PIL import Image, ImageDraw
from src.audio import audio
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, get_stage_boss_info
from src.entities.boss import _notify_shield_block
from src.entities.bosses.base import BaseBossEncounter
from src.graphics.animation import AnimatedSprite

_APORIA_TEX_CACHE: dict[str, arcade.Texture] = {}


def get_doubt_orb_texture() -> arcade.Texture:
    """Textura de Orbe de Duda (cristal/espejo flotante que sostiene la Fase Paradoja)."""
    key = "aporia_doubt_orb"
    if key in _APORIA_TEX_CACHE:
        return _APORIA_TEX_CACHE[key]

    img = Image.new("RGBA", (42, 42), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Halo exterior magenta
    d.ellipse((2, 2, 40, 40), fill=(195, 58, 175, 95))
    # Diamante espejo
    d.polygon([(21, 3), (38, 21), (21, 39), (4, 21)], fill=(120, 32, 138, 240), outline=(255, 165, 238, 255))
    d.polygon([(21, 10), (31, 21), (21, 32), (11, 21)], fill=(255, 135, 225, 235), outline=(255, 245, 255, 255))
    d.ellipse((17, 17, 25, 25), fill=(255, 255, 255, 255))

    tex = arcade.Texture(name=key, image=img)
    _APORIA_TEX_CACHE[key] = tex
    return tex


def get_paradox_shard_texture(kind: str = "truth") -> arcade.Texture:
    """Textura de fragmento prismático ('truth' dorado, 'wall' violeta invertido, 'reflect' blanco-magenta)."""
    key = f"aporia_shard_{kind}"
    if key in _APORIA_TEX_CACHE:
        return _APORIA_TEX_CACHE[key]

    img = Image.new("RGBA", (28, 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if kind == "truth":
        outer = (255, 200, 68, 235)
        inner = (255, 250, 210, 255)
    elif kind == "reflect":
        outer = (255, 70, 195, 250)
        inner = (255, 255, 255, 255)
    else:  # wall (invertido desde las paredes hacia el centro)
        outer = (195, 78, 245, 240)
        inner = (245, 210, 255, 255)

    d.polygon([(2, 10), (12, 2), (26, 10), (12, 18)], fill=outer, outline=(255, 245, 255, 240))
    d.polygon([(8, 10), (13, 6), (22, 10), (13, 14)], fill=inner)

    tex = arcade.Texture(name=key, image=img)
    _APORIA_TEX_CACHE[key] = tex
    return tex


class ParadoxShard(arcade.Sprite):
    """Proyectil prismático (desde Aporía, invertido desde los muros o reflejado por el espejo)."""

    def __init__(
        self,
        x: float,
        y: float,
        target_x: float,
        target_y: float,
        speed: float = 4.8,
        damage: int = 18,
        kind: str = "truth",
    ):
        super().__init__(get_paradox_shard_texture(kind))
        self.center_x = x
        self.center_y = y
        self.damage = damage
        self.kind = kind
        self.age = 0.0
        dx = target_x - x
        dy = target_y - y
        dist = math.hypot(dx, dy) or 1.0
        self.change_x = (dx / dist) * speed
        self.change_y = (dy / dist) * speed
        self.angle = -math.degrees(math.atan2(dy, dx))

    def update(self, delta_time: float = 1 / 60):
        self.age += delta_time
        self.center_x += self.change_x
        self.center_y += self.change_y


class DoubtOrb(arcade.Sprite):
    """Orbe de Duda que sostiene la Fase Paradoja de Aporía; los jugadores deben romperlos todos."""

    def __init__(
        self,
        x: float,
        y: float,
        max_hp: int = 140,
        orbit_angle: float = 0.0,
        orbit_speed: float = 0.0,
        orbit_rx: float = 285.0,
        orbit_ry: float = 145.0,
    ):
        super().__init__(get_doubt_orb_texture())
        self.center_x = x
        self.center_y = y
        self.max_hp = max_hp
        self.hp = max_hp
        self.orbit_angle = orbit_angle
        self.orbit_speed = orbit_speed
        self.orbit_rx = orbit_rx
        self.orbit_ry = orbit_ry
        self.pulse = random.uniform(0.0, math.tau)

    def apply_element_hit(self, element: str, base_damage: int) -> bool:
        self.hp = max(0, self.hp - base_damage)
        return self.hp <= 0

    def update_orb(self, delta_time: float):
        self.pulse += delta_time * 5.0
        self.angle = (self.angle + 75.0 * delta_time) % 360
        if self.orbit_speed != 0.0:
            self.orbit_angle = (self.orbit_angle + self.orbit_speed * delta_time) % math.tau
            self.center_x = SCREEN_WIDTH / 2.0 + math.cos(self.orbit_angle) * self.orbit_rx
            self.center_y = SCREEN_HEIGHT / 2.0 + math.sin(self.orbit_angle) * self.orbit_ry

    def draw_hp_bar(self):
        bw, bh = 38, 5
        left = self.center_x - bw / 2
        bottom = self.top + 5
        ratio = max(0.0, self.hp / max(1, self.max_hp))
        arcade.draw_lbwh_rectangle_filled(left, bottom, bw, bh, arcade.color.DARK_RED)
        if ratio > 0:
            arcade.draw_lbwh_rectangle_filled(left, bottom, bw * ratio, bh, (255, 118, 214))
        arcade.draw_lbwh_rectangle_outline(left, bottom, bw, bh, arcade.color.WHITE, 1)


class WallPortalFlare:
    """Aviso breve en una pared antes de disparar un fragmento invertido hacia el centro/jugador."""

    def __init__(self, x: float, y: float, target_x: float, target_y: float, speed: float, damage: int, delay: float = 0.55):
        self.x = x
        self.y = y
        self.target_x = target_x
        self.target_y = target_y
        self.speed = speed
        self.damage = damage
        self.delay = delay
        self.timer = delay
        self.fired = False

    @property
    def progress(self) -> float:
        return 1.0 - max(0.0, self.timer / max(0.01, self.delay))

    def update(self, delta_time: float) -> ParadoxShard | None:
        if self.fired:
            return None
        self.timer -= delta_time
        if self.timer <= 0:
            self.fired = True
            return ParadoxShard(self.x, self.y, self.target_x, self.target_y, speed=self.speed, damage=self.damage, kind="wall")
        return None

    def draw(self):
        if self.fired:
            return
        p = self.progress
        r = 10.0 + 16.0 * p
        arcade.draw_circle_filled(self.x, self.y, r * 0.65, (235, 95, 255, int(90 + 110 * p)))
        arcade.draw_circle_outline(self.x, self.y, r, (255, 190, 255, 235), 2.0)


class AporiaBody(AnimatedSprite):
    """Cuerpo nebuloso de Aporía con reacciones elementales."""

    def __init__(self, stage: int, max_hp: int):
        super().__init__(
            sprite_dir="assets/sprites/boss",
            display_size=120,
            hitbox_size=86,
            fallback_color=(255, 118, 214),
        )
        self.stage = stage
        self.boss_info = get_stage_boss_info(stage)
        self.center_x = SCREEN_WIDTH / 2.0
        self.center_y = SCREEN_HEIGHT / 2.0 + 30.0
        self.max_hp = max_hp
        self.hp = max_hp
        self.last_damage_taken = 0
        self.last_reaction_triggered = ""

        self.status: str | None = None
        self.status_timer = 0.0
        self.burn_tick = 0.0
        self.reaction_text = ""
        self.reaction_timer = 0.0
        self.status_label = arcade.Text("", 0, 0, arcade.color.WHITE, 12, anchor_x="center", bold=True)

    def apply_element_hit(self, element: str, base_damage: int, damage_mult: float = 1.0) -> bool:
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

        final_damage = max(1, int(round(final_damage * damage_mult)))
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

    def draw_status_overlay(self):
        text = self.reaction_text if self.reaction_timer > 0 else (f"[{self.status.upper()}]" if self.status else "")
        if text:
            self.status_label.text = text
            self.status_label.x = self.center_x
            self.status_label.y = self.bottom - 18
            self.status_label.draw()


class AporiaEncounter(BaseBossEncounter):
    """Stage 6 — Aporía, la Nebulosa de la Paradoja (Fase Verdad vs. Fase Paradoja con Espejo y Orbes de Duda)."""

    def __init__(self, stage: int = 6, num_players: int = 1):
        super().__init__(stage=stage, num_players=num_players)
        coop = self.scaling["coop"]
        max_hp = max(2000, int(round(2200 * coop)))
        self.orb_hp = max(120, int(round(145 * coop)))
        self.shard_damage = max(18, int(round(20 * self.scaling["boss_damage_scale"])))
        self.reflect_damage = max(22, int(round(25 * self.scaling["boss_damage_scale"])))
        self.shard_speed = min(6.2, 4.7 + 0.10 * (stage - 1))

        self.boss = AporiaBody(stage=stage, max_hp=max_hp)
        self.boss_list = arcade.SpriteList()
        self.boss_list.append(self.boss)
        # Reutilizamos tentacle_list para los Orbes de Duda: así main.py ya les aplica hechizos, melee, rayos y gatito!
        self.tentacle_list = arcade.SpriteList()
        self.shard_list = arcade.SpriteList()
        self.wall_flares: list[WallPortalFlare] = []
        self.last_block_label = "¡REFLEJADO!"

        # Estados: "truth" (vulnerable dorado) <-> "paradox" (espejo reflectante + Orbes de Duda + disparos desde muros)
        self.mode = "truth"
        self.truth_duration = 6.5
        self.mode_timer = 4.2  # Primer cambio a Paradoja rápido para presentar la mecánica
        self.announced_tier = 1

        self.drift_phase = 0.0
        self.shoot_timer = 1.25
        self.wall_wave_timer = 1.15
        self.pending_reflects = 0
        self.reflect_cooldown = 0.0
        self.paradox_broken_bonus = False

        accent = tuple(self.boss_info["door_accent"])
        self.boss_title_label = arcade.Text(
            f"STAGE {stage} — {self.boss_info['boss_title'].upper()}",
            SCREEN_WIDTH / 2,
            34,
            accent,
            11,
            anchor_x="center",
            bold=True,
        )
        self.mode_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            56,
            arcade.color.GOLD,
            10,
            anchor_x="center",
            bold=True,
        )
        self.banner_queue.append((
            "FASE VERDAD (Dorado): ¡Ataca a Aporía! Prepárate cuando invierta el espejo",
            arcade.color.GOLD,
        ))

    @property
    def hp_tier(self) -> int:
        """1 (100-66%: 2 Orbes fijos), 2 (66-33%: 3 Orbes orbitando), 3 (33-0%: 4 Orbes rápidos)."""
        ratio = self.boss.hp / max(1, self.boss.max_hp)
        if ratio > 2.0 / 3.0:
            return 1
        if ratio > 1.0 / 3.0:
            return 2
        return 3

    @property
    def is_shielded(self) -> bool:
        return self.mode == "paradox"

    def _enter_paradox_mode(self, vfx=None):
        """Activa Fase Paradoja: espejo reflectante sobre Aporía + aparición de 2, 3 o 4 Orbes de Duda."""
        self.mode = "paradox"
        self.paradox_broken_bonus = False
        self.wall_wave_timer = 0.85
        self.tentacle_list = arcade.SpriteList()

        tier = self.hp_tier
        orb_count = 2 if tier == 1 else (3 if tier == 2 else 4)
        orbit_spd = 0.0 if tier == 1 else (0.55 if tier == 2 else 0.82)
        base_ang = random.uniform(0.0, math.tau)

        for i in range(orb_count):
            ang = base_ang + (i / orb_count) * math.tau
            rx = 275.0 if tier >= 2 else 255.0
            ry = 140.0 if tier >= 2 else 125.0
            ox = SCREEN_WIDTH / 2.0 + math.cos(ang) * rx
            oy = SCREEN_HEIGHT / 2.0 + math.sin(ang) * ry
            orb = DoubtOrb(
                ox,
                oy,
                max_hp=self.orb_hp,
                orbit_angle=ang,
                orbit_speed=orbit_spd,
                orbit_rx=rx,
                orbit_ry=ry,
            )
            self.tentacle_list.append(orb)
            if vfx:
                vfx.ring_burst(ox, oy, (255, 118, 214), count=14, speed=150, size=11)

        audio.play_sfx("special", volume=0.68)
        if vfx:
            vfx.ring_burst(self.boss.center_x, self.boss.center_y, (255, 118, 214), count=26, speed=210, size=14)
            vfx.add_shake(5.5, 0.25)

        self.banner_queue.append((
            f"¡FASE PARADOJA (FASE {tier}/3)! ¡NO golpees a Aporía (refleja)! Rompe los {orb_count} Orbes de Duda",
            tuple(self.boss_info["door_accent"]),
        ))

    def _enter_truth_mode(self, from_paradox_break: bool = True, vfx=None):
        """Al romper todos los Orbes de Duda, la paradoja colapsa y Aporía entra en Fase Verdad vulnerable."""
        self.mode = "truth"
        self.mode_timer = self.truth_duration
        self.shoot_timer = 1.15
        self.wall_flares.clear()
        self.paradox_broken_bonus = from_paradox_break and (self.hp_tier >= 3)

        audio.play_sfx("door_unlock", volume=0.65)
        if vfx:
            vfx.ring_burst(self.boss.center_x, self.boss.center_y, arcade.color.GOLD, count=28, speed=220, size=15)
            vfx.add_shake(6.0, 0.24)

        bonus_txt = " (+25% DAÑO)" if self.paradox_broken_bonus else ""
        self.banner_queue.append((
            f"¡PARADOJA ROTA — FASE VERDAD! ¡Ataca a Aporía ahora{bonus_txt}!",
            arcade.color.GOLD,
        ))

    def _fire_truth_prism_volley(self, players: arcade.SpriteList, vfx=None):
        """En Fase Verdad, Aporía dispara abanicos prismáticos dorados."""
        alive = [p for p in players if p.is_alive]
        if not alive:
            return
        target = min(alive, key=lambda p: math.hypot(p.center_x - self.boss.center_x, p.center_y - self.boss.center_y))
        bx, by = self.boss.center_x, self.boss.center_y
        self.boss.facing_right = target.center_x >= bx
        self.boss.trigger_attack_animation(0.22)

        base_ang = math.atan2(target.center_y - by, target.center_x - bx)
        tier = self.hp_tier
        angles = (
            (-0.44, -0.22, 0.0, 0.22, 0.44)
            if tier <= 2
            else (-0.55, -0.33, -0.11, 0.11, 0.33, 0.55)
        )
        for off in angles:
            ang = base_ang + off
            self.shard_list.append(
                ParadoxShard(
                    bx,
                    by,
                    bx + math.cos(ang) * 120.0,
                    by + math.sin(ang) * 120.0,
                    speed=self.shard_speed,
                    damage=self.shard_damage,
                    kind="truth",
                )
            )
        if vfx:
            vfx.burst(bx, by, arcade.color.GOLD, count=7, speed=110, size=9, lifetime=0.2)

    def _spawn_inverted_wall_wave(self, players: arcade.SpriteList):
        """En Fase Paradoja, los proyectiles nacen desde las PAREDES hacia adentro (perspectiva invertida)."""
        alive = [p for p in players if p.is_alive]
        if not alive:
            return
        tier = self.hp_tier
        # Fase 1: 2 muros opuestos (4 fragmentos) | Fase 2: 4 muros (6 fragmentos) | Fase 3: 4 muros (8 fragmentos)
        count = 4 if tier == 1 else (6 if tier == 2 else 8)
        walls = random.choice([("N", "S"), ("E", "W")]) if tier == 1 else ("N", "S", "E", "W")
        spd = self.shard_speed * (0.90 if tier == 1 else (0.98 if tier == 2 else 1.06))

        for i in range(count):
            w = walls[i % len(walls)]
            if w == "N":
                sx, sy = random.uniform(110.0, SCREEN_WIDTH - 110.0), SCREEN_HEIGHT - 56.0
            elif w == "S":
                sx, sy = random.uniform(110.0, SCREEN_WIDTH - 110.0), 56.0
            elif w == "E":
                sx, sy = SCREEN_WIDTH - 56.0, random.uniform(100.0, SCREEN_HEIGHT - 100.0)
            else:
                sx, sy = 56.0, random.uniform(100.0, SCREEN_HEIGHT - 100.0)

            target = random.choice(alive)
            # Apunta hacia el jugador con una leve dispersión para crear patrones cruzados esquivables
            tx = target.center_x + random.uniform(-65.0, 65.0)
            ty = target.center_y + random.uniform(-55.0, 55.0)
            self.wall_flares.append(
                WallPortalFlare(sx, sy, tx, ty, speed=spd, damage=self.shard_damage, delay=0.58)
            )

    def try_damage_boss(self, element: str, base_damage: int, hit_sprite=None, vfx=None) -> tuple[bool, int, bool]:
        if self.mode == "paradox":
            # Espejo Paradoja: 0 daño a Aporía y refleja un proyectil espejo hacia el jugador!
            self.pending_reflects = min(3, self.pending_reflects + 1)
            return False, 0, True

        mult = 1.25 if self.paradox_broken_bonus else 1.0
        died = self.boss.apply_element_hit(element, base_damage, damage_mult=mult)
        dealt = self.boss.last_damage_taken

        new_tier = self.hp_tier
        if new_tier > self.announced_tier and not died:
            self.announced_tier = new_tier
            if vfx:
                vfx.ring_burst(self.boss.center_x, self.boss.center_y, (255, 118, 214), count=22, speed=195, size=13)
            if new_tier == 2:
                self.banner_queue.append(("¡APORÍA FASE 2/3 (66%)! Los Orbes de Duda ahora orbitan + 4 muros", (255, 118, 214)))
            elif new_tier == 3:
                self.banner_queue.append(("¡APORÍA FASE FINAL 3/3 (33%)! Paradoja Absoluta: 4 Orbes rápidos", arcade.color.RED_ORANGE))

        if died:
            self.tentacle_list.clear()
            self.shard_list.clear()
            self.wall_flares.clear()
        return died, dealt, False

    def update(self, delta_time: float, players: arcade.SpriteList, wall_list=None, vfx=None, spell_list=None):
        if self.is_defeated:
            return

        if self.reflect_cooldown > 0:
            self.reflect_cooldown = max(0.0, self.reflect_cooldown - delta_time)

        if self.boss.update_status(delta_time):
            self.tentacle_list.clear()
            self.shard_list.clear()
            self.wall_flares.clear()
            return

        # 1) Deriva suave de Aporía
        self.drift_phase += delta_time * (1.2 if self.mode == "truth" else 0.75)
        amp_x = 185.0 if self.mode == "truth" else 75.0
        amp_y = 55.0 if self.mode == "truth" else 35.0
        tx = SCREEN_WIDTH / 2.0 + math.sin(self.drift_phase) * amp_x
        ty = SCREEN_HEIGHT / 2.0 + 30.0 + math.cos(self.drift_phase * 1.4) * amp_y
        self.boss.change_x = (tx - self.boss.center_x) * min(1.0, delta_time * 3.0)
        self.boss.change_y = (ty - self.boss.center_y) * min(1.0, delta_time * 3.0)
        self.boss.center_x += self.boss.change_x
        self.boss.center_y += self.boss.change_y

        # 2) Lógica según Fase Verdad vs. Fase Paradoja
        if self.mode == "truth":
            self.mode_timer -= delta_time
            self.shoot_timer -= delta_time
            if self.shoot_timer <= 0:
                self.shoot_timer = 1.45 if self.hp_tier <= 2 else 1.15
                self._fire_truth_prism_volley(players, vfx=vfx)

            if self.mode_timer <= 0:
                self._enter_paradox_mode(vfx=vfx)
        else:  # paradox
            # Actualizar Orbes de Duda; cuando todos han sido destruidos, colapsa a Fase Verdad!
            for orb in list(self.tentacle_list):
                orb.update_orb(delta_time)

            if len(self.tentacle_list) == 0:
                self._enter_truth_mode(from_paradox_break=True, vfx=vfx)
            else:
                # Disparos reflejados cuando un jugador golpea el espejo de Aporía por error
                if self.pending_reflects > 0 and self.reflect_cooldown <= 0:
                    self.pending_reflects -= 1
                    self.reflect_cooldown = 0.24
                    alive = [p for p in players if p.is_alive]
                    if alive:
                        t = min(alive, key=lambda p: math.hypot(p.center_x - self.boss.center_x, p.center_y - self.boss.center_y))
                        self.shard_list.append(
                            ParadoxShard(
                                self.boss.center_x,
                                self.boss.center_y,
                                t.center_x,
                                t.center_y,
                                speed=6.8,
                                damage=self.reflect_damage,
                                kind="reflect",
                            )
                        )
                        audio.play_sfx("reaction", volume=0.45)
                        if vfx:
                            vfx.ring_burst(self.boss.center_x, self.boss.center_y, (255, 80, 200), count=10, speed=150, size=10)

                # Oleadas invertidas desde los muros hacia adentro
                self.wall_wave_timer -= delta_time
                if self.wall_wave_timer <= 0:
                    self.wall_wave_timer = 2.05 if self.hp_tier == 1 else (1.75 if self.hp_tier == 2 else 1.50)
                    self._spawn_inverted_wall_wave(players)

        # Actualizar avisos de muros y convertirlos en proyectiles entrantes
        for flare in list(self.wall_flares):
            spawned = flare.update(delta_time)
            if spawned is not None:
                self.shard_list.append(spawned)
            if flare.fired:
                self.wall_flares.remove(flare)

        # Daño de contacto directo con Aporía
        for p in players:
            if p.is_alive and arcade.check_for_collision(p, self.boss):
                dmg = p.take_damage(self.shard_damage, source="boss")
                if dmg > 0:
                    audio.play_sfx("player_hit", volume=0.5)
                    if vfx:
                        vfx.burst(p.center_x, p.center_y, (255, 118, 214), count=8, speed=120)
                        vfx.spawn_text(f"-{dmg}", p.center_x, p.top + 10, arcade.color.RED_ORANGE, 12)
                elif p.was_last_hit_blocked:
                    _notify_shield_block(p, vfx=vfx)

        # Actualizar proyectiles prismáticos
        self.shard_list.update(delta_time)
        for sh in list(self.shard_list):
            out = (
                sh.center_x < 16 or sh.center_x > SCREEN_WIDTH - 16
                or sh.center_y < 16 or sh.center_y > SCREEN_HEIGHT - 16
            )
            # Los proyectiles nacidos en el borde ("wall") ignoran colisión con pared sus primeros 0.22s para poder entrar
            hit_wall = (
                wall_list is not None
                and not (sh.kind == "wall" and sh.age < 0.22)
                and arcade.check_for_collision_with_list(sh, wall_list)
            )
            if out or hit_wall:
                sh.remove_from_sprite_lists()
                continue
            for p in players:
                if p.is_alive and arcade.check_for_collision(sh, p):
                    dmg = p.take_damage(sh.damage, source="boss")
                    if dmg > 0:
                        audio.play_sfx("player_hit", volume=0.52)
                        if vfx:
                            c = (255, 80, 200) if sh.kind == "reflect" else ((255, 205, 70) if sh.kind == "truth" else (210, 110, 255))
                            vfx.burst(p.center_x, p.center_y, c, count=9, speed=125)
                            lbl = f"-{dmg} ¡ESPEJO!" if sh.kind == "reflect" else f"-{dmg}"
                            vfx.spawn_text(lbl, p.center_x, p.top + 10, arcade.color.RED_ORANGE, 12)
                    elif p.was_last_hit_blocked:
                        _notify_shield_block(p, vfx=vfx)
                    sh.remove_from_sprite_lists()
                    break

    def draw(self):
        bx, by = self.boss.center_x, self.boss.center_y

        # Atmósfera sutil violeta-espejo durante Fase Paradoja
        if self.mode == "paradox":
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (42, 10, 48, 42))

        # 1) Avisos de disparo invertido en las paredes
        for flare in self.wall_flares:
            flare.draw()

        # 2) Enlaces de energía entre Aporía y los Orbes de Duda
        if self.mode == "paradox":
            for orb in self.tentacle_list:
                arcade.draw_line(bx, by, orb.center_x, orb.center_y, (255, 118, 214, 145), 2.5)
            self.tentacle_list.draw()
            for orb in self.tentacle_list:
                orb.draw_hp_bar()

        # 3) Cuerpo de Aporía + Aura Verdad (Dorada) o Espejo Paradoja (Rombo Magenta)
        if not self.is_defeated:
            arcade.draw_ellipse_filled(bx, by - 48, 92, 24, (14, 6, 20, 160))
            self.boss_list.draw()
            if self.mode == "paradox":
                # Espejo geométrico en rombo avisando claramente: ¡NO ATAQUES AQUÍ, REFLEJA!
                r = 72.0 + 4.0 * math.sin(self.drift_phase * 5.0)
                pts = [(bx, by + r), (bx + r, by), (bx, by - r), (bx - r, by)]
                arcade.draw_polygon_filled(pts, (225, 70, 195, 48))
                arcade.draw_polygon_outline(pts, (255, 170, 245, 245), 3.5)
                arcade.draw_circle_outline(bx, by, r * 0.78, (255, 255, 255, 175), 1.8)
            else:
                r = 66.0 + 3.5 * math.sin(self.drift_phase * 4.0)
                arcade.draw_circle_filled(bx, by, r, (255, 210, 70, 34))
                arcade.draw_circle_outline(bx, by, r, (255, 224, 96, 220), 2.8)
            self.boss.draw_status_overlay()

        # 4) Proyectiles prismáticos
        self.shard_list.draw()

        # 5) Barra de vida inferior con marcas de 33% / 66% y estado Verdad / Paradoja
        if not self.is_defeated:
            bar_w = 440
            bar_h = 15
            left = SCREEN_WIDTH / 2 - bar_w / 2
            bottom = 14
            ratio = max(0.0, self.boss.hp / max(1, self.boss.max_hp))
            tier = self.hp_tier
            accent = tuple(self.boss_info["door_accent"])

            arcade.draw_lbwh_rectangle_filled(left - 6, bottom - 4, bar_w + 12, bar_h + 26, (16, 12, 22, 215))
            arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w, bar_h, arcade.color.DARK_RED)
            bar_col = accent if self.mode == "paradox" else arcade.color.GOLD
            arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w * ratio, bar_h, bar_col)
            for frac in (1.0 / 3.0, 2.0 / 3.0):
                mx = left + bar_w * frac
                arcade.draw_line(mx, bottom, mx, bottom + bar_h, (18, 12, 26, 215), 1.8)
            arcade.draw_lbwh_rectangle_outline(left, bottom, bar_w, bar_h, arcade.color.WHITE, 2)
            self.boss_title_label.text = f"STAGE {self.stage} — APORÍA (FASE {tier}/3 · {self.boss.hp}/{self.boss.max_hp})"
            self.boss_title_label.draw()

            if self.mode == "paradox":
                self.mode_label.text = (
                    f"FASE PARADOJA (ESPEJO ACTIVO: ¡NO la golpees!) — Rompe los Orbes de Duda ({len(self.tentacle_list)})"
                )
                self.mode_label.color = accent
            else:
                bonus = " [+25% DAÑO]" if self.paradox_broken_bonus else ""
                self.mode_label.text = (
                    f"FASE VERDAD (DORADO){bonus} — ¡ATACA A APORÍA! ({max(0.0, self.mode_timer):.1f}s)"
                )
                self.mode_label.color = arcade.color.GOLD
            self.mode_label.draw()

    def to_net_dict(self) -> dict:
        return {
            "kind": "aporia",
            "bid": self.boss_info["boss_id"],
            "title": f"STAGE {self.stage} — APORÍA (FASE {self.hp_tier}/3 · {self.boss.hp}/{self.boss.max_hp})",
            "col": list(self.boss_info["door_accent"]),
            "x": round(self.boss.center_x, 1),
            "y": round(self.boss.center_y, 1),
            "fr": self.boss.facing_right,
            "hp": self.boss.hp,
            "mhp": self.boss.max_hp,
            "mode": self.mode,
            "mt": round(max(0.0, self.mode_timer), 1),
            "orbs": [
                {"x": round(o.center_x, 1), "y": round(o.center_y, 1), "hp": o.hp, "mhp": o.max_hp, "a": round(o.angle, 1)}
                for o in self.tentacle_list
            ],
            "flares": [
                {"x": round(f.x, 1), "y": round(f.y, 1), "p": round(f.progress, 2)}
                for f in self.wall_flares
            ],
            "shards": [
                {"x": round(s.center_x, 1), "y": round(s.center_y, 1), "a": round(s.angle, 1), "k": s.kind}
                for s in self.shard_list
            ],
        }
