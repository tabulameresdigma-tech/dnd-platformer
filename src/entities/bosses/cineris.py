import math
import random
import arcade
from PIL import Image, ImageDraw
from src.audio import audio
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, get_stage_boss_info
from src.entities.boss import _notify_shield_block
from src.entities.bosses.base import BaseBossEncounter
from src.graphics.animation import AnimatedSprite

_CINERIS_TEX_CACHE: dict[str, arcade.Texture] = {}


def get_nova_ember_texture(kind: str = "red") -> arcade.Texture:
    """Textura de ascua/proyectil de supernova (rojo incandescente o azul estelar)."""
    key = f"cineris_ember_{kind}"
    if key in _CINERIS_TEX_CACHE:
        return _CINERIS_TEX_CACHE[key]

    img = Image.new("RGBA", (26, 26), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if kind == "blue":
        halo = (70, 175, 255, 130)
        mid = (125, 225, 255, 245)
        core = (240, 252, 255, 255)
    else:
        halo = (225, 62, 24, 135)
        mid = (255, 146, 48, 250)
        core = (255, 244, 185, 255)

    d.ellipse((1, 1, 25, 25), fill=halo)
    # Forma estrellada de 4 puntas + núcleo candente
    d.polygon([(13, 2), (17, 9), (24, 13), (17, 17), (13, 24), (9, 17), (2, 13), (9, 9)], fill=mid)
    d.ellipse((8, 8, 18, 18), fill=core)

    tex = arcade.Texture(name=key, image=img)
    _CINERIS_TEX_CACHE[key] = tex
    return tex


class NovaEmber(arcade.Sprite):
    """Proyectil de ceniza incandescente / estrella azul disparado por Cineris."""

    def __init__(
        self,
        x: float,
        y: float,
        target_x: float,
        target_y: float,
        speed: float = 4.6,
        damage: int = 18,
        kind: str = "red",
    ):
        super().__init__(get_nova_ember_texture(kind))
        self.center_x = x
        self.center_y = y
        self.damage = damage
        self.kind = kind
        dx = target_x - x
        dy = target_y - y
        dist = math.hypot(dx, dy) or 1.0
        self.change_x = (dx / dist) * speed
        self.change_y = (dy / dist) * speed

    def update(self, delta_time: float = 1 / 60):
        self.center_x += self.change_x
        self.center_y += self.change_y
        self.angle = (self.angle + 260 * delta_time) % 360


class AshZone:
    """Zona del suelo con contraste claro: AZUL (enfriada/segura), ÁMBAR (aviso) y ROJO (ceniza ardiente)."""

    def __init__(
        self,
        x: float,
        y: float,
        radius: float = 64.0,
        warn_duration: float = 1.2,
        burn_duration: float = 4.5,
        damage: int = 18,
        initial_state: str = "warn",
        safe_duration: float = 5.7,
        is_pattern: bool = False,
    ):
        self.x = x
        self.y = y
        self.radius = radius
        self.warn_duration = warn_duration
        self.burn_duration = burn_duration
        self.safe_duration = safe_duration
        self.cool_duration = 0.8
        self.damage = damage
        self.is_pattern = is_pattern

        self.state = initial_state  # "safe" (azul sin daño) | "warn" (aviso) -> "burn" (rojo) -> "cool" (azul desvaneciendo)
        self.timer = safe_duration if initial_state == "safe" else warn_duration
        self.pulse = random.uniform(0.0, math.tau)
        self.finished = False

    @property
    def progress(self) -> float:
        if self.state == "warn":
            return 1.0 - max(0.0, self.timer / max(0.01, self.warn_duration))
        if self.state == "burn":
            return max(0.0, self.timer / max(0.01, self.burn_duration))
        if self.state == "safe":
            return max(0.0, self.timer / max(0.01, self.safe_duration))
        return max(0.0, self.timer / max(0.01, self.cool_duration))

    def update(self, delta_time: float, players: arcade.SpriteList, vfx=None):
        if self.finished:
            return
        self.pulse += delta_time * 7.0
        self.timer -= delta_time

        if self.state == "safe":
            # Zona enfriada azul: 0 daño, indica claramente dónde refugiarse
            if self.timer <= 0:
                self.finished = True
        elif self.state == "warn":
            if self.timer <= 0:
                self.state = "burn"
                self.timer = self.burn_duration
                if vfx:
                    vfx.burst(self.x, self.y, (255, 90, 30), count=6, speed=95, size=9, lifetime=0.28)
        elif self.state == "burn":
            for p in players:
                if not p.is_alive:
                    continue
                if math.hypot(p.center_x - self.x, p.center_y - self.y) <= (self.radius - 6.0):
                    dmg = p.take_damage(self.damage, source="boss")
                    if dmg > 0:
                        audio.play_sfx("player_hit", volume=0.48)
                        if vfx:
                            vfx.burst(p.center_x, p.center_y, (255, 80, 30), count=8, speed=110, size=10)
                            vfx.spawn_text(f"-{dmg} ¡CENIZA!", p.center_x, p.top + 10, arcade.color.ORANGE_RED, 12)
                    elif p.was_last_hit_blocked:
                        _notify_shield_block(p, vfx=vfx)
            if self.timer <= 0:
                self.state = "cool"
                self.timer = self.cool_duration
        else:  # cool (se enfría a azul y se desvanece sin hacer daño)
            if self.timer <= 0:
                self.finished = True

    def draw(self):
        if self.finished:
            return
        p = self.progress
        if self.state == "safe":
            # AZUL FRÍO — Zona enfriada segura (sin daño)
            glow = 1.5 * math.sin(self.pulse * 0.6)
            arcade.draw_circle_filled(self.x, self.y, self.radius + glow, (34, 130, 225, 72))
            arcade.draw_circle_filled(self.x, self.y, self.radius * 0.72, (72, 185, 255, 58))
            arcade.draw_circle_outline(self.x, self.y, self.radius, (115, 225, 255, 215), 2.5)
        elif self.state == "warn":
            # ÁMBAR / NARANJA — Aviso claro antes de encenderse en rojo
            arcade.draw_circle_filled(self.x, self.y, self.radius * p, (255, 165, 35, int(45 + 85 * p)))
            arcade.draw_circle_outline(self.x, self.y, self.radius, (255, 215, 75, 240), 2.8)
        elif self.state == "burn":
            # ROJO INCANDESCENTE — Ceniza ardiente (hace daño)
            wobble = 3.0 * math.sin(self.pulse)
            arcade.draw_circle_filled(self.x, self.y, self.radius + wobble * 0.4, (210, 28, 18, 150))
            arcade.draw_circle_filled(self.x, self.y, self.radius * 0.68, (255, 92, 24, 145))
            arcade.draw_circle_outline(self.x, self.y, self.radius, (255, 160, 55, 240), 2.8)
        else:  # cool (se enfría en azul claro antes de desaparecer)
            alpha = int(125 * p)
            arcade.draw_circle_filled(self.x, self.y, self.radius * (0.85 + 0.15 * p), (65, 175, 245, alpha))
            arcade.draw_circle_outline(self.x, self.y, self.radius, (130, 225, 255, alpha), 1.8)


class CinerisBody(AnimatedSprite):
    """Cuerpo estelar de Cineris con reacciones elementales y tinte dinámico Rojo/Azul."""

    def __init__(self, stage: int, max_hp: int):
        super().__init__(
            sprite_dir="assets/sprites/boss",
            display_size=120,
            hitbox_size=88,
            fallback_color=(255, 146, 56),
        )
        self.stage = stage
        self.boss_info = get_stage_boss_info(stage)
        self.center_x = SCREEN_WIDTH / 2.0
        self.center_y = SCREEN_HEIGHT - 138.0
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


class CinerisEncounter(BaseBossEncounter):
    """Stage 2 — Cineris, la Nova del Devenir (Heráclito / Panta Rhei: suelo mutante y ciclo de Supernova)."""

    # Puntos de patrulla en arco para que Cineris se mueva dinámicamente dejando rastro de ceniza
    PATROL_POINTS = [
        (210.0, SCREEN_HEIGHT - 135.0),
        (SCREEN_WIDTH - 210.0, SCREEN_HEIGHT - 135.0),
        (SCREEN_WIDTH - 190.0, 175.0),
        (210.0, 175.0),
        (SCREEN_WIDTH / 2.0, SCREEN_HEIGHT / 2.0 + 35.0),
    ]

    def __init__(self, stage: int = 2, num_players: int = 1):
        super().__init__(stage=stage, num_players=num_players)
        coop = self.scaling["coop"]
        max_hp = max(1800, int(round(2000 * coop)))
        self.ember_damage = max(16, int(round(18 * self.scaling["boss_damage_scale"])))
        self.ash_damage = max(16, int(round(18 * self.scaling["boss_damage_scale"])))
        self.ember_speed = min(6.2, 4.7 + 0.14 * (stage - 1))

        self.boss = CinerisBody(stage=stage, max_hp=max_hp)
        self.boss_list = arcade.SpriteList()
        self.boss_list.append(self.boss)
        self.orb_list = arcade.SpriteList()
        self.ash_zones: list[AshZone] = []

        # Máquina de estados: "red" (Fulgor Rojo) -> "nova" (Estallido + cambio de suelo) -> "blue" (Brasa Azul) -> "red"
        self.mode = "red"
        self.red_duration = 7.5
        self.nova_duration = 0.85
        self.blue_duration = 5.5
        self.mode_timer = self.red_duration

        self.target_idx = 0
        self.shoot_timer = 1.2
        self.trail_timer = 0.85
        self.player_ash_timer = 2.2
        self.pattern_index = 0
        self.aura_pulse = 0.0

        # Onda visual del estallido de supernova
        self.nova_ring_timer = 0.0
        self.nova_ring_duration = 0.6
        self.nova_origin = (SCREEN_WIDTH / 2.0, SCREEN_HEIGHT / 2.0)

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
            accent,
            10,
            anchor_x="center",
            bold=True,
        )
        # Iniciar desde el principio mostrando zonas opuestas (ROJO ardiendo vs AZUL enfriado seguro)
        self._spawn_floor_mutation_pattern()

    @property
    def is_enraged(self) -> bool:
        return self.boss.hp <= self.boss.max_hp * 0.40

    def _overlaps_any_zone(self, x: float, y: float, radius: float) -> bool:
        """Garantiza que ninguna zona nueva se sobreponga sobre otra zona activa (azul o roja)."""
        for z in self.ash_zones:
            if math.hypot(x - z.x, y - z.y) < (radius + z.radius + 8.0):
                return True
        return False

    def _spawn_floor_mutation_pattern(self):
        """Alterna patrones opuestos sin ningún solapamiento entre zonas AZULES (seguras) y ROJAS (ardientes)."""
        pat = self.pattern_index % 4
        self.pattern_index += 1
        warn_dur = 1.25
        burn_dur = 5.4 if not self.is_enraged else 5.8
        safe_dur = warn_dur + burn_dur

        # Pares con separación geométrica garantizada (> r1 + r2 + margen)
        quad_a = [(200, 375, 58.0), (332, 375, 58.0), (628, 165, 58.0), (760, 165, 58.0)]
        quad_b = [(628, 375, 58.0), (760, 375, 58.0), (200, 165, 58.0), (332, 165, 58.0)]
        outer = [
            (155, 140, 52.0), (155, 270, 52.0), (155, 400, 52.0),
            (805, 140, 52.0), (805, 270, 52.0), (805, 400, 52.0),
            (480, 102, 52.0), (480, 438, 52.0),
        ]
        inner = [(480, 270, 92.0)]

        if pat == 0:
            hot_specs, cool_specs = quad_a, quad_b
        elif pat == 1:
            hot_specs, cool_specs = quad_b, quad_a
        elif pat == 2:
            hot_specs, cool_specs = outer, inner
        else:
            hot_specs, cool_specs = inner, outer

        # Limpiar todas las zonas anteriores del patrón y cualquier rastro que choque con el nuevo patrón (azul o rojo)
        all_new_specs = cool_specs + hot_specs
        self.ash_zones = [
            z for z in self.ash_zones
            if (not z.is_pattern) and all(
                math.hypot(z.x - sx, z.y - sy) >= (z.radius + sr + 8.0)
                for sx, sy, sr in all_new_specs
            )
        ]

        # Primero zonas AZULES seguras (0 daño) y luego las ROJAS ardientes (jamás se enciman)
        for zx, zy, zr in cool_specs:
            self.ash_zones.append(
                AshZone(
                    zx,
                    zy,
                    radius=zr,
                    initial_state="safe",
                    safe_duration=safe_dur,
                    damage=0,
                    is_pattern=True,
                )
            )
        for zx, zy, zr in hot_specs:
            self.ash_zones.append(
                AshZone(
                    zx,
                    zy,
                    radius=zr,
                    warn_duration=warn_dur,
                    burn_duration=burn_dur,
                    damage=self.ash_damage,
                    initial_state="warn",
                    is_pattern=True,
                )
            )

    def _fire_volley(self, players: arcade.SpriteList, vfx=None):
        alive = [p for p in players if p.is_alive]
        if not alive:
            return
        target = min(alive, key=lambda p: math.hypot(p.center_x - self.boss.center_x, p.center_y - self.boss.center_y))
        self.boss.facing_right = target.center_x >= self.boss.center_x
        self.boss.trigger_attack_animation(0.22)

        dx = target.center_x - self.boss.center_x
        dy = target.center_y - self.boss.center_y
        base_ang = math.atan2(dy, dx)

        if self.mode == "red":
            # En Fulgor Rojo: abanico de 5 ascuas rápidas + ocasional anillo expansivo si está enfurecida
            angles = (base_ang - 0.44, base_ang - 0.22, base_ang, base_ang + 0.22, base_ang + 0.44)
            kind = "red"
            spd = self.ember_speed * (1.12 if self.is_enraged else 1.0)
        else:
            # En Brasa Azul: abanico de 4 estrellas azules (mantiene presión mientras el jugador aprovecha la vulnerabilidad)
            angles = (base_ang - 0.36, base_ang - 0.12, base_ang + 0.12, base_ang + 0.36)
            kind = "blue"
            spd = self.ember_speed * 0.92

        for ang in angles:
            self.orb_list.append(
                NovaEmber(
                    self.boss.center_x,
                    self.boss.center_y,
                    self.boss.center_x + math.cos(ang) * 120.0,
                    self.boss.center_y + math.sin(ang) * 120.0,
                    speed=spd,
                    damage=self.ember_damage,
                    kind=kind,
                )
            )

        if vfx:
            col = (255, 146, 56) if kind == "red" else (110, 220, 255)
            vfx.burst(self.boss.center_x, self.boss.center_y, col, count=7, speed=110, size=9, lifetime=0.22)

    def _trigger_supernova_burst(self, vfx=None):
        """Estallido de Supernova: anillo de 12 ascuas + mutación inmediata del suelo -> entra en Brasa Azul."""
        bx, by = self.boss.center_x, self.boss.center_y
        self.nova_origin = (bx, by)
        self.nova_ring_timer = self.nova_ring_duration

        count = 14 if self.is_enraged else 12
        offset = random.uniform(0.0, math.tau)
        for i in range(count):
            ang = offset + (i / count) * math.tau
            self.orb_list.append(
                NovaEmber(
                    bx,
                    by,
                    bx + math.cos(ang) * 120.0,
                    by + math.sin(ang) * 120.0,
                    speed=self.ember_speed * 0.86,
                    damage=self.ember_damage,
                    kind="red",
                )
            )

        self._spawn_floor_mutation_pattern()
        audio.play_sfx("explosion", volume=0.72)
        if vfx:
            vfx.ring_burst(bx, by, (255, 140, 48), count=28, speed=230, size=15)
            vfx.ring_burst(bx, by, (110, 225, 255), count=16, speed=165, size=11)
            vfx.add_shake(7.5, 0.28)

        self.mode = "blue"
        self.mode_timer = self.blue_duration
        self.shoot_timer = 1.25
        self.banner_queue.append((
            "¡BRASA AZUL! El suelo muta — ¡Cineris es vulnerable (+35% daño)!",
            arcade.color.CYAN,
        ))

    def try_damage_boss(self, element: str, base_damage: int, hit_sprite=None, vfx=None) -> tuple[bool, int, bool]:
        if self.mode == "nova":
            return False, 0, True

        # En Fulgor Rojo resiste 50% del daño; en Brasa Azul recibe 135% (premia adaptarse a su ciclo)
        mult = 0.55 if self.mode == "red" else 1.35
        died = self.boss.apply_element_hit(element, base_damage, damage_mult=mult)
        dealt = self.boss.last_damage_taken
        if died:
            self.orb_list.clear()
            self.ash_zones.clear()
        return died, dealt, False

    def update(self, delta_time: float, players: arcade.SpriteList, wall_list=None, vfx=None, spell_list=None):
        if self.is_defeated:
            return

        self.aura_pulse += delta_time * 5.0
        if self.nova_ring_timer > 0:
            self.nova_ring_timer = max(0.0, self.nova_ring_timer - delta_time)

        if self.boss.update_status(delta_time):
            self.orb_list.clear()
            self.ash_zones.clear()
            return

        # Transiciones del ciclo de Supernova
        self.mode_timer -= delta_time
        if self.mode == "red":
            if self.mode_timer <= 0:
                self.mode = "nova"
                self.mode_timer = self.nova_duration
                audio.play_sfx("boss_ray", volume=0.55)
                self.banner_queue.append((
                    "¡ESTALLIDO DE NOVA INMINENTE! ¡Prepárate para cambiar de posición!",
                    (255, 146, 56),
                ))
        elif self.mode == "nova":
            if self.mode_timer <= 0:
                self._trigger_supernova_burst(vfx=vfx)
        elif self.mode == "blue":
            if self.mode_timer <= 0:
                self.mode = "red"
                self.mode_timer = self.red_duration * (0.85 if self.is_enraged else 1.0)
                self.target_idx = random.randrange(len(self.PATROL_POINTS))
                self._spawn_floor_mutation_pattern()
                audio.play_sfx("special", volume=0.6)
                if vfx:
                    vfx.ring_burst(self.boss.center_x, self.boss.center_y, (255, 110, 40), count=20, speed=180, size=13)
                self.banner_queue.append((
                    "¡FULGOR ROJO! Cineris renace en llamas — ¡no te quedes quieto!",
                    (255, 146, 56),
                ))

        # Movimiento dinámico: rápida en Fulgor Rojo, lenta y expuesta en Brasa Azul, quieta al cargar Nova
        if self.mode == "red":
            tx, ty = self.PATROL_POINTS[self.target_idx]
            dx = tx - self.boss.center_x
            dy = ty - self.boss.center_y
            dist = math.hypot(dx, dy)
            spd = (210.0 if self.is_enraged else 175.0) * delta_time
            if dist < 24.0:
                next_idx = random.randrange(len(self.PATROL_POINTS))
                if next_idx == self.target_idx:
                    next_idx = (next_idx + 1) % len(self.PATROL_POINTS)
                self.target_idx = next_idx
            else:
                self.boss.change_x = (dx / dist) * spd
                self.boss.change_y = (dy / dist) * spd
                self.boss.center_x += self.boss.change_x
                self.boss.center_y += self.boss.change_y

            # Rastro de ceniza ardiente detrás de Cineris (solo en espacio neutro, nunca sobre zonas azules)
            self.trail_timer -= delta_time
            if self.trail_timer <= 0:
                self.trail_timer = 1.15 if not self.is_enraged else 0.9
                if not self._overlaps_any_zone(self.boss.center_x, self.boss.center_y, 44.0):
                    self.ash_zones.append(
                        AshZone(
                            self.boss.center_x,
                            self.boss.center_y,
                            radius=44.0,
                            warn_duration=0.95,
                            burn_duration=3.2,
                            damage=self.ash_damage,
                        )
                    )
        elif self.mode == "blue":
            # En Brasa Azul se desplaza suavemente hacia el centro superior
            tx, ty = SCREEN_WIDTH / 2.0 + math.sin(self.aura_pulse * 0.45) * 140.0, SCREEN_HEIGHT / 2.0 + 70.0
            self.boss.change_x = (tx - self.boss.center_x) * min(1.0, delta_time * 1.8)
            self.boss.change_y = (ty - self.boss.center_y) * min(1.0, delta_time * 1.8)
            self.boss.center_x += self.boss.change_x
            self.boss.center_y += self.boss.change_y
        else:
            self.boss.change_x = 0.0
            self.boss.change_y = 0.0

        # Mecánica filosófica central ("Nadie se baña dos veces en el mismo río"):
        # enciende ceniza donde están parados los jugadores fuera de las zonas azules enfriadas
        if self.mode != "nova":
            self.player_ash_timer -= delta_time
            if self.player_ash_timer <= 0:
                self.player_ash_timer = 2.05 if not self.is_enraged else 1.65
                for p in players:
                    if p.is_alive and not self._overlaps_any_zone(p.center_x, p.center_y, 50.0):
                        self.ash_zones.append(
                            AshZone(
                                p.center_x,
                                p.center_y,
                                radius=50.0,
                                warn_duration=1.05,
                                burn_duration=3.6,
                                damage=self.ash_damage,
                            )
                        )

            self.shoot_timer -= delta_time
            if self.shoot_timer <= 0:
                if self.mode == "red":
                    self.shoot_timer = 1.45 if not self.is_enraged else 1.15
                else:
                    self.shoot_timer = 1.85
                self._fire_volley(players, vfx=vfx)

        # Limitar solo las zonas dinámicas sueltas (rastro/jugador) sin borrar nunca el patrón azul/rojo de la arena
        pattern_zones = [z for z in self.ash_zones if z.is_pattern]
        extra_zones = [z for z in self.ash_zones if not z.is_pattern]
        if len(extra_zones) > 8:
            extra_zones = extra_zones[-8:]
        self.ash_zones = pattern_zones + extra_zones

        for zone in list(self.ash_zones):
            zone.update(delta_time, players, vfx=vfx)
            if zone.finished:
                self.ash_zones.remove(zone)

        # Daño de contacto directo con Cineris
        for p in players:
            if p.is_alive and arcade.check_for_collision(p, self.boss):
                dmg = p.take_damage(self.ember_damage, source="boss")
                if dmg > 0:
                    audio.play_sfx("player_hit", volume=0.5)
                    if vfx:
                        vfx.burst(p.center_x, p.center_y, (255, 120, 40), count=8, speed=120)
                        vfx.spawn_text(f"-{dmg}", p.center_x, p.top + 10, arcade.color.RED_ORANGE, 12)
                elif p.was_last_hit_blocked:
                    _notify_shield_block(p, vfx=vfx)

        # Actualizar ascuas/proyectiles
        self.orb_list.update(delta_time)
        for orb in list(self.orb_list):
            out_of_bounds = (
                orb.center_x < 24 or orb.center_x > SCREEN_WIDTH - 24
                or orb.center_y < 24 or orb.center_y > SCREEN_HEIGHT - 24
            )
            if out_of_bounds or (wall_list is not None and arcade.check_for_collision_with_list(orb, wall_list)):
                orb.remove_from_sprite_lists()
                continue
            for p in players:
                if p.is_alive and arcade.check_for_collision(orb, p):
                    dmg = p.take_damage(orb.damage, source="boss")
                    if dmg > 0:
                        audio.play_sfx("player_hit", volume=0.5)
                        if vfx:
                            c = (110, 225, 255) if orb.kind == "blue" else (255, 146, 56)
                            vfx.burst(p.center_x, p.center_y, c, count=8, speed=120)
                            vfx.spawn_text(f"-{dmg}", p.center_x, p.top + 10, arcade.color.RED_ORANGE, 12)
                    elif p.was_last_hit_blocked:
                        _notify_shield_block(p, vfx=vfx)
                    orb.remove_from_sprite_lists()
                    break

    def draw(self):
        # 1) Zonas de ceniza mutante en el suelo
        for zone in self.ash_zones:
            zone.draw()

        # 2) Onda expansiva visual del Estallido de Nova
        if self.nova_ring_timer > 0:
            t = 1.0 - (self.nova_ring_timer / self.nova_ring_duration)
            ox, oy = self.nova_origin
            rad = 45.0 + t * 520.0
            a = int(230 * (1.0 - t))
            arcade.draw_circle_outline(ox, oy, rad, (255, 156, 52, a), max(2.0, 12.0 * (1.0 - t)))
            arcade.draw_circle_outline(ox, oy, max(10.0, rad - 24.0), (120, 225, 255, a), max(1.5, 6.0 * (1.0 - t)))

        # 3) Sombra + Aura estelar alrededor de Cineris según su fase (Rojo / Carga Nova / Brasa Azul)
        if not self.is_defeated:
            bx, by = self.boss.center_x, self.boss.center_y
            arcade.draw_ellipse_filled(bx, by - 48, 92, 26, (10, 6, 12, 160))

            pulse_r = 66.0 + 5.0 * math.sin(self.aura_pulse)
            if self.mode == "red":
                arcade.draw_circle_filled(bx, by, pulse_r, (255, 92, 28, 42))
                arcade.draw_circle_outline(bx, by, pulse_r, (255, 148, 56, 225), 3.0)
            elif self.mode == "nova":
                prog = 1.0 - max(0.0, self.mode_timer / self.nova_duration)
                arcade.draw_circle_filled(bx, by, 72.0 - 28.0 * prog, (255, 210, 90, int(90 + 110 * prog)))
                arcade.draw_circle_outline(bx, by, 95.0 - 45.0 * prog, (255, 240, 180, 245), 4.0)
            else:  # blue
                arcade.draw_circle_filled(bx, by, pulse_r - 6.0, (70, 195, 255, 42))
                arcade.draw_circle_outline(bx, by, pulse_r - 6.0, (125, 232, 255, 230), 2.5)

            self.boss_list.draw()
            self.boss.draw_status_overlay()

        # 4) Proyectiles
        self.orb_list.draw()

        # 5) Barra de vida inferior + estado de fase
        if not self.is_defeated:
            bar_w = 420
            bar_h = 15
            left = SCREEN_WIDTH / 2 - bar_w / 2
            bottom = 14
            ratio = max(0.0, self.boss.hp / max(1, self.boss.max_hp))
            bar_col = (105, 225, 255) if self.mode == "blue" else tuple(self.boss_info["door_accent"])

            arcade.draw_lbwh_rectangle_filled(left - 6, bottom - 4, bar_w + 12, bar_h + 26, (16, 12, 22, 215))
            arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w, bar_h, arcade.color.DARK_RED)
            arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w * ratio, bar_h, bar_col)
            arcade.draw_lbwh_rectangle_outline(left, bottom, bar_w, bar_h, arcade.color.WHITE, 2)
            self.boss_title_label.draw()

            if self.mode == "red":
                self.mode_label.text = f"FULGOR ROJO · Refúgiate en AZUL (frío) y evita ROJO — Nova en {max(0.0, self.mode_timer):.1f}s"
                self.mode_label.color = (255, 160, 75)
            elif self.mode == "nova":
                self.mode_label.text = "¡ESTALLIDO DE SUPERNOVA! ¡El suelo está mutando!"
                self.mode_label.color = arcade.color.YELLOW
            else:
                self.mode_label.text = f"BRASA AZUL — ¡VULNERABLE (+35% daño)! ({max(0.0, self.mode_timer):.1f}s)"
                self.mode_label.color = arcade.color.CYAN
            self.mode_label.draw()

    def to_net_dict(self) -> dict:
        return {
            "kind": "cineris",
            "bid": self.boss_info["boss_id"],
            "title": f"STAGE {self.stage} — {self.boss_info['boss_title'].upper()}",
            "col": list(self.boss_info["door_accent"]),
            "x": round(self.boss.center_x, 1),
            "y": round(self.boss.center_y, 1),
            "fr": self.boss.facing_right,
            "hp": self.boss.hp,
            "mhp": self.boss.max_hp,
            "mode": self.mode,
            "mt": round(max(0.0, self.mode_timer), 1),
            "nr": round(self.nova_ring_timer, 2),
            "nrd": self.nova_ring_duration,
            "no": [round(self.nova_origin[0], 1), round(self.nova_origin[1], 1)],
            "zones": [
                {"x": round(z.x, 1), "y": round(z.y, 1), "r": z.radius, "st": z.state, "p": round(z.progress, 2)}
                for z in self.ash_zones
            ],
            "orbs": [
                {"x": round(o.center_x, 1), "y": round(o.center_y, 1), "a": round(o.angle, 1), "k": o.kind}
                for o in self.orb_list
            ],
        }
