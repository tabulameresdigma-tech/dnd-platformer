import math
import random
import arcade
from PIL import Image, ImageDraw
from src.audio import audio
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, get_stage_boss_info
from src.entities.bosses.aion import PAD_COORDS, PAD_RADIUS, PAD_FORGIVENESS, draw_arrow_icon
from src.entities.bosses.aporia import DoubtOrb
from src.entities.bosses.base import BaseBossEncounter
from src.entities.bosses.nihil import BlackHoleHazard
from src.entities.bosses.nomos import _point_to_segment_distance, draw_wide_beam_quad
from src.graphics.animation import AnimatedSprite

_TABULA_TEX_CACHE: dict[str, arcade.Texture] = {}

MEMORY_NAMES = [
    "MEMORIA: CAVERNA",
    "MEMORIA: DEVENIR",
    "MEMORIA: RETORNO",
    "MEMORIA: ALBEDRÍO",
    "MEMORIA: VOLUNTAD",
    "MEMORIA: HUMILDAD",
]


def _instakill_player(player, label: str = "¡BORRADO POR TABULA!", vfx=None):
    """Todos los ataques de Tabula son instakill (ignoran escudos e invulnerabilidad)."""
    if not player.is_alive:
        return
    player.invuln_timer = 0.0
    player.take_damage(9999, source="instakill")
    audio.play_sfx("explosion", volume=0.78)
    if vfx:
        vfx.ring_burst(player.center_x, player.center_y, (255, 245, 200), count=24, speed=220, size=15)
        vfx.spawn_text(label, player.center_x, player.top + 18, arcade.color.RED_ORANGE, 13, lifetime=1.35)


def get_singularity_orb_texture(kind: str = "white") -> arcade.Texture:
    """Textura de orbe de Singularidad Blanca (instakill)."""
    key = f"tabula_orb_{kind}"
    if key in _TABULA_TEX_CACHE:
        return _TABULA_TEX_CACHE[key]

    img = Image.new("RGBA", (28, 28), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if kind == "reflect":
        halo = (255, 110, 215, 165)
        mid = (255, 210, 245, 245)
        core = (255, 255, 255, 255)
    else:
        halo = (255, 224, 120, 155)
        mid = (255, 248, 220, 245)
        core = (255, 255, 255, 255)

    d.ellipse((1, 1, 27, 27), fill=halo)
    d.polygon([(14, 2), (18, 10), (26, 14), (18, 18), (14, 26), (10, 18), (2, 14), (10, 10)], fill=mid)
    d.ellipse((9, 9, 19, 19), fill=core)

    tex = arcade.Texture(name=key, image=img)
    _TABULA_TEX_CACHE[key] = tex
    return tex


def get_memory_fragment_texture() -> arcade.Texture:
    """Textura de Fragmento de Memoria dorado-prismático (Fase 3: Tabula Rasa)."""
    key = "tabula_memory_fragment"
    if key in _TABULA_TEX_CACHE:
        return _TABULA_TEX_CACHE[key]

    img = Image.new("RGBA", (36, 36), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((2, 2, 34, 34), fill=(255, 215, 70, 105))
    d.polygon([(18, 3), (31, 18), (18, 33), (5, 18)], fill=(255, 215, 64, 245), outline=(255, 255, 235, 255))
    d.polygon([(18, 9), (25, 18), (18, 27), (11, 18)], fill=(120, 240, 255, 240))
    d.ellipse((15, 15, 21, 21), fill=(255, 255, 255, 255))

    tex = arcade.Texture(name=key, image=img)
    _TABULA_TEX_CACHE[key] = tex
    return tex


class SingularityOrb(arcade.Sprite):
    """Proyectil blanco-dorado instakill lanzado por Tabula y sus ecos."""

    def __init__(self, x: float, y: float, tx: float, ty: float, speed: float = 4.9, kind: str = "white"):
        super().__init__(get_singularity_orb_texture(kind))
        self.center_x = x
        self.center_y = y
        self.kind = kind
        dx, dy = tx - x, ty - y
        dist = math.hypot(dx, dy) or 1.0
        self.change_x = (dx / dist) * speed
        self.change_y = (dy / dist) * speed

    def update(self, delta_time: float = 1 / 60):
        self.center_x += self.change_x
        self.center_y += self.change_y
        self.angle = (self.angle + 240 * delta_time) % 360


class SingularityZone:
    """Eco de Cineris en Tabula: AZUL enfriado (0 daño) vs. ROJO-BLANCO incandescente (INSTAKILL)."""

    def __init__(self, x: float, y: float, radius: float, is_safe: bool, duration: float = 5.2, warn_time: float = 1.3):
        self.x = x
        self.y = y
        self.radius = radius
        self.state = "safe" if is_safe else "warn"  # "safe" | "warn" -> "burn"
        self.warn_time = warn_time
        self.burn_time = max(1.0, duration - warn_time)
        self.timer = duration if is_safe else warn_time
        self.finished = False
        self.pulse = random.uniform(0.0, math.tau)

    @property
    def progress(self) -> float:
        if self.state == "warn":
            return 1.0 - max(0.0, self.timer / max(0.01, self.warn_time))
        if self.state == "burn":
            return max(0.0, self.timer / max(0.01, self.burn_time))
        return max(0.0, self.timer / 5.2)

    def update(self, delta_time: float, players: arcade.SpriteList, vfx=None):
        if self.finished:
            return
        self.pulse += delta_time * 7.5
        self.timer -= delta_time
        if self.state == "safe":
            if self.timer <= 0:
                self.finished = True
        elif self.state == "warn":
            if self.timer <= 0:
                self.state = "burn"
                self.timer = self.burn_time
        else:  # burn -> INSTAKILL!
            for p in players:
                if p.is_alive and math.hypot(p.center_x - self.x, p.center_y - self.y) <= (self.radius - 6.0):
                    _instakill_player(p, "¡INCINERADO POR LA SINGULARIDAD!", vfx=vfx)
            if self.timer <= 0:
                self.finished = True

    def draw(self):
        if self.finished:
            return
        p = self.progress
        if self.state == "safe":
            arcade.draw_circle_filled(self.x, self.y, self.radius, (40, 140, 235, 72))
            arcade.draw_circle_outline(self.x, self.y, self.radius, (125, 230, 255, 220), 2.5)
        elif self.state == "warn":
            arcade.draw_circle_filled(self.x, self.y, self.radius * p, (255, 195, 70, int(45 + 85 * p)))
            arcade.draw_circle_outline(self.x, self.y, self.radius, (255, 235, 130, 240), 2.8)
        else:
            arcade.draw_circle_filled(self.x, self.y, self.radius, (235, 45, 35, 155))
            arcade.draw_circle_filled(self.x, self.y, self.radius * 0.62, (255, 235, 180, 155))
            arcade.draw_circle_outline(self.x, self.y, self.radius, (255, 255, 235, 245), 3.0)


class MemoryFragment(arcade.Sprite):
    """Orbe de Memoria: necesario para poder dañar a Tabula por un breve momento; en Fases 2 y 3 se mueve por la sala."""

    def __init__(self, x: float, y: float, mem_name: str, move_speed: float = 0.0):
        super().__init__(get_memory_fragment_texture())
        self.center_x = x
        self.center_y = y
        self.mem_name = mem_name
        self.move_speed = move_speed
        ang = random.uniform(0.0, math.tau)
        self.vx = math.cos(ang) * move_speed
        self.vy = math.sin(ang) * move_speed
        self.steer_timer = random.uniform(1.0, 2.2)
        self.pulse = random.uniform(0.0, math.tau)
        self.label = arcade.Text(mem_name, x, y + 24, arcade.color.GOLD, 8, anchor_x="center", bold=True)

    def set_speed(self, move_speed: float):
        if abs(move_speed - self.move_speed) < 1e-3:
            return
        self.move_speed = move_speed
        if move_speed <= 0:
            self.vx, self.vy = 0.0, 0.0
        else:
            cur = math.hypot(self.vx, self.vy)
            if cur > 1e-3:
                self.vx = (self.vx / cur) * move_speed
                self.vy = (self.vy / cur) * move_speed
            else:
                ang = random.uniform(0.0, math.tau)
                self.vx = math.cos(ang) * move_speed
                self.vy = math.sin(ang) * move_speed

    def update_fragment(self, delta_time: float):
        self.pulse += delta_time * 5.0
        self.angle = (self.angle + 85 * delta_time) % 360
        if self.move_speed > 0.0:
            self.steer_timer -= delta_time
            if self.steer_timer <= 0:
                self.steer_timer = random.uniform(1.1, 2.2)
                ang = math.atan2(self.vy, self.vx) + random.uniform(-0.85, 0.85)
                self.vx = math.cos(ang) * self.move_speed
                self.vy = math.sin(ang) * self.move_speed

            self.center_x += self.vx * delta_time
            self.center_y += self.vy * delta_time
            # Rebotar suavemente dentro del área jugable de la sala
            if self.center_x < 105.0:
                self.center_x = 105.0
                self.vx = abs(self.vx)
            elif self.center_x > SCREEN_WIDTH - 105.0:
                self.center_x = SCREEN_WIDTH - 105.0
                self.vx = -abs(self.vx)
            if self.center_y < 95.0:
                self.center_y = 95.0
                self.vy = abs(self.vy)
            elif self.center_y > SCREEN_HEIGHT - 125.0:
                self.center_y = SCREEN_HEIGHT - 125.0
                self.vy = -abs(self.vy)

    def draw_overlay(self):
        r = 24.0 + 4.0 * math.sin(self.pulse)
        arcade.draw_circle_outline(self.center_x, self.center_y, r, (255, 235, 120, 215), 2.2)
        self.label.x = self.center_x
        self.label.y = self.center_y + 26
        self.label.draw()


class TabulaBody(AnimatedSprite):
    """Cuerpo de Tabula (real o clon ilusorio en Fase 1)."""

    def __init__(self, stage: int, x: float, y: float, max_hp: int, is_real: bool = True, tell: str = "none"):
        super().__init__(
            sprite_dir="assets/sprites/boss",
            display_size=132 if is_real else 132,
            hitbox_size=94,
            fallback_color=(255, 245, 200),
        )
        self.stage = stage
        self.boss_info = get_stage_boss_info(stage)
        self.is_real = is_real
        self.tell = tell  # "none", "no_shadow", "flicker"
        self.has_shadow = (tell != "no_shadow")
        self.anchor_x = x
        self.anchor_y = y
        self.center_x = x
        self.center_y = y
        self.max_hp = max_hp
        self.hp = max_hp
        self.last_damage_taken = 0
        self.last_reaction_triggered = ""

        self.status: str | None = None
        self.status_timer = 0.0
        self.burn_tick = 0.0
        self.reaction_text = ""
        self.reaction_timer = 0.0
        self.flicker_clock = random.uniform(0.0, 0.5)
        self.is_flickering = False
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

    def update_body(self, delta_time: float) -> bool:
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

        if self.tell == "flicker":
            self.flicker_clock += delta_time
            if (self.flicker_clock % 0.72) < 0.14:
                self.alpha = 148
                self.is_flickering = True
            else:
                self.alpha = 255
                self.is_flickering = False
        else:
            self.alpha = 255
            self.is_flickering = False

        self.update_animation(delta_time)
        return False

    def draw_shadow(self):
        if not self.has_shadow:
            return
        arcade.draw_ellipse_filled(self.center_x, self.center_y - 52, 98, 26, (18, 14, 28, 165))

    def draw_overhead_bar(self):
        bw, bh = 80, 7
        left = self.center_x - bw / 2
        bottom = self.top + 8
        ratio = max(0.0, min(1.0, self.hp / max(1, self.max_hp)))
        arcade.draw_lbwh_rectangle_filled(left - 2, bottom - 2, bw + 4, bh + 4, (14, 12, 22, 220))
        arcade.draw_lbwh_rectangle_filled(left, bottom, bw, bh, arcade.color.DARK_RED)
        if ratio > 0:
            arcade.draw_lbwh_rectangle_filled(left, bottom, bw * ratio, bh, (255, 245, 200))
        arcade.draw_lbwh_rectangle_outline(left, bottom, bw, bh, arcade.color.WHITE, 1.2)

    def draw_status_overlay(self):
        text = self.reaction_text if self.reaction_timer > 0 else (f"[{self.status.upper()}]" if self.status else "")
        if text:
            self.status_label.text = text
            self.status_label.x = self.center_x
            self.status_label.y = self.bottom - 18
            self.status_label.draw()


class TabulaEncounter(BaseBossEncounter):
    """Stage 7 (Jefe Final) — Tabula, la Singularidad Blanca.

    - HP monumental (6000 base * coop), muy superior a todos los demás jefes.
    - TODOS sus ataques son INSTAKILL.
    - Fase 1 (100%-66%): Ecos de Umbrael (clones), Cineris (suelo azul/rojo) y Aporía (espejo + 2 Orbes de Duda).
    - Fase 2 (66%-33%): Ecos de Nihil (agujero negro móvil), Nomos (2 rayos móviles) y Aión (mini-secuencia de 3 flechas).
    - Fase 3 (33%-0%): TABULA RASA — borrado blanco de la sala + sello de habilidades especiales;
      recoge Fragmentos de Memoria para activar Escritura Propia (x2.5 daño + desbloqueo) y vencerlo!
    """

    RAY_HALF_WIDTH = 52.0

    def __init__(self, stage: int = 7, num_players: int = 1, memory_orbs_unlocked: bool = False):
        super().__init__(stage=stage, num_players=num_players)
        self.memory_orbs_unlocked = memory_orbs_unlocked
        coop = self.scaling["coop"]
        max_hp = max(5500, int(round(6000 * coop)))
        self.clone_hp = max(240, int(round(280 * coop)))
        self.doubt_orb_hp = max(140, int(round(165 * coop)))
        self.orb_speed = 5.0

        self.boss = TabulaBody(stage=stage, x=SCREEN_WIDTH / 2.0, y=SCREEN_HEIGHT - 135.0, max_hp=max_hp, is_real=True)
        self.boss_list = arcade.SpriteList()
        self.boss_list.append(self.boss)
        self.clones: list[TabulaBody] = []
        self.tentacle_list = arcade.SpriteList()  # Orbes de Duda (Eco de Aporía)
        self.orb_list = arcade.SpriteList()
        self.zones: list[SingularityZone] = []
        self.memory_list = arcade.SpriteList()

        self.announced_phase = 1
        self.drift_phase = 0.0
        self.pulse = 0.0
        self.shoot_timer = 1.25

        # --- Sub-estados Fase 1 (Umbrael + Cineris + Aporía) ---
        self.p1_event_timer = 4.5
        self.p1_event_cycle = 0
        self.p1_split_active = False
        self.p1_split_timer = 0.0
        self.p1_mirror_active = False
        self.p1_pending_reflects = 0
        self.p1_reflect_cd = 0.0
        self.p1_floor_flip = 0

        # --- Sub-estados Fase 2 (Nihil + Nomos + Aión) ---
        self.black_hole = BlackHoleHazard()
        self.black_hole.state = "absent"
        self.black_hole.timer = 1.2
        self.p2_event_timer = 4.2
        self.p2_event_cycle = 0
        # Rayos dobles (Eco de Nomos; también usados en Fase 3)
        self.ray_state = "none"  # "none" | "aiming" | "firing"
        self.ray_timer = 0.0
        self.ray_angle = -math.pi / 2.0
        self.ray_angles: list[float] = []
        self.ray_ends: list[tuple[float, float]] = []
        self.ray_locked = False
        # Mini-ritual de 3 flechas (Eco de Aión)
        self.ritual_active = False
        self.ritual_seq: list[str] = []
        self.ritual_step = 0
        self.ritual_timer = 0.0
        self.ritual_step_dur = 2.05
        self.ritual_flash = 0.0
        self.ritual_players_ok = False

        # --- Orbes de Memoria (activos en TODAS las fases: solo tomándolos puedes pegarle a Tabula) ---
        self.whiteout_level = 0.0  # 0.0 .. 0.65 resplandor blanco de borrado en Fase 3
        self.memory_buff_timer = 0.0  # > 0 => Tabula vulnerable por un breve momento!
        self.memory_spawn_timer = 0.15  # Primer orbe aparece de inmediato al entrar
        self.memory_idx = 0
        self.spiral_angle = 0.0
        self.spiral_tick = 0.0

        self.last_block_label = "¡TOMA UNA MEMORIA!"
        accent = tuple(self.boss_info["door_accent"])
        self.boss_title_label = arcade.Text(
            f"JEFE FINAL — TABULA, LA SINGULARIDAD BLANCA ({max_hp}/{max_hp})",
            SCREEN_WIDTH / 2,
            34,
            accent,
            11,
            anchor_x="center",
            bold=True,
        )
        self.phase_label = arcade.Text("", SCREEN_WIDTH / 2, 56, accent, 10, anchor_x="center", bold=True)
        self.warn_label = arcade.Text("", SCREEN_WIDTH / 2, SCREEN_HEIGHT - 76, arcade.color.RED_ORANGE, 13, anchor_x="center", bold=True)
        self.wall_header = arcade.Text("ECO DE AIÓN — SIGUE LAS 3 FLECHAS", SCREEN_WIDTH / 2, 476, arcade.color.CYAN, 9, anchor_x="center", bold=True)

        if self.memory_orbs_unlocked:
            self.banner_queue.append((
                "¡TABULA! Sello de Anámnesis activo — ¡Toma un Orbe de Memoria para poder pegarle! (Todo ataque MATA)",
                accent,
            ))
        else:
            self.banner_queue.append((
                "¡TABULA ES INMORTAL! No tienes los Orbes de Memoria — Retírate por el SUR y habla con Mnemosiel",
                arcade.color.RED_ORANGE,
            ))

    @property
    def hp_phase(self) -> int:
        """1 (100%-66%), 2 (66%-33%), 3 (33%-0% Tabula Rasa)."""
        ratio = self.boss.hp / max(1, self.boss.max_hp)
        if ratio > 2.0 / 3.0:
            return 1
        if ratio > 1.0 / 3.0:
            return 2
        return 3

    @property
    def is_shielded(self) -> bool:
        return self.p1_mirror_active or (self.memory_buff_timer <= 0.0)

    def _memory_speed_for_phase(self, phase: int) -> float:
        # Fase 1: quietos | Fase 2: se mueven suavemente | Fase 3: se mueven rápido por toda la sala
        if phase <= 1:
            return 0.0
        if phase == 2:
            return 120.0
        return 180.0

    def _memory_duration_for_phase(self, phase: int) -> float:
        # Ventana breve para pegarle a Tabula al tomar un orbe de memoria
        if phase <= 1:
            return 4.5
        if phase == 2:
            return 3.8
        return 3.3

    def _memory_damage_mult_for_phase(self, phase: int) -> float:
        if phase <= 1:
            return 2.0
        if phase == 2:
            return 2.2
        return 2.5

    def _clear_all_sub_mechanics(self):
        for c in list(self.clones):
            c.remove_from_sprite_lists()
        self.clones.clear()
        self.boss_list = arcade.SpriteList()
        if self.boss.hp > 0:
            self.boss_list.append(self.boss)
        self.tentacle_list.clear()
        self.zones.clear()
        self.p1_split_active = False
        self.p1_mirror_active = False
        self.ray_state = "none"
        self.ritual_active = False
        self.black_hole.state = "absent"

    def _on_phase_transition(self, new_phase: int, vfx=None):
        self._clear_all_sub_mechanics()
        self.orb_list.clear()
        audio.play_sfx("explosion", volume=0.8)
        if vfx:
            vfx.ring_burst(self.boss.center_x, self.boss.center_y, (255, 245, 200), count=34, speed=260, size=18)
            vfx.add_shake(10.0, 0.4)

        if new_phase == 2:
            self.black_hole = BlackHoleHazard()
            self.p2_event_timer = 3.5
            for frag in self.memory_list:
                frag.set_speed(self._memory_speed_for_phase(2))
            self.banner_queue.append((
                "¡FASE 2/3 (66%)! ¡Los Orbes de Memoria ahora SE MUEVEN! Agujero Negro, Rayos y Aión",
                arcade.color.CYAN,
            ))
        elif new_phase == 3:
            self.memory_spawn_timer = 0.4
            self.p2_event_timer = 5.0
            for frag in self.memory_list:
                frag.set_speed(self._memory_speed_for_phase(3))
            self.banner_queue.append((
                "¡FASE FINAL 3/3 (33%) — TABULA RASA! Orbes veloces — ¡atrápalo para romper el borrado y pegarle!",
                arcade.color.GOLD,
            ))

    # --- Mecánicas Eco Fase 1 ---
    def _spawn_cineris_echo(self):
        self.zones.clear()
        flip = self.p1_floor_flip % 2
        self.p1_floor_flip += 1
        quad_a = [(200, 375, 58.0), (332, 375, 58.0), (628, 165, 58.0), (760, 165, 58.0)]
        quad_b = [(628, 375, 58.0), (760, 375, 58.0), (200, 165, 58.0), (332, 165, 58.0)]
        hot, cool = (quad_a, quad_b) if flip == 0 else (quad_b, quad_a)
        for zx, zy, zr in cool:
            self.zones.append(SingularityZone(zx, zy, zr, is_safe=True, duration=5.4))
        for zx, zy, zr in hot:
            self.zones.append(SingularityZone(zx, zy, zr, is_safe=False, duration=5.4, warn_time=1.35))
        self.banner_queue.append(("Eco de Cineris: ¡Suelo AZUL seguro · ROJO mortal!", (255, 160, 80)))

    def _spawn_umbrael_echo(self, vfx=None):
        slots = [(215.0, SCREEN_HEIGHT - 145.0), (SCREEN_WIDTH / 2.0, SCREEN_HEIGHT - 132.0), (SCREEN_WIDTH - 215.0, SCREEN_HEIGHT - 145.0)]
        random.shuffle(slots)
        tells = ["none", "no_shadow", "flicker"]
        random.shuffle(tells)

        real_ratio = max(0.2, min(1.0, self.boss.hp / max(1, self.boss.max_hp)))
        c_cur = max(140, int(round(self.clone_hp * real_ratio)))
        c_max = max(c_cur, int(round(c_cur / real_ratio)))

        self.clones.clear()
        self.boss_list = arcade.SpriteList()
        for (px, py), tell in zip(slots, tells):
            if tell == "none":
                self.boss.anchor_x, self.boss.anchor_y = px, py
                self.boss.center_x, self.boss.center_y = px, py
                self.boss_list.append(self.boss)
            else:
                cl = TabulaBody(self.stage, px, py, max_hp=c_max, is_real=False, tell=tell)
                cl.hp = c_cur
                self.clones.append(cl)
                self.boss_list.append(cl)
            if vfx:
                vfx.ring_burst(px, py, (255, 245, 200), count=14, speed=160, size=11)

        self.p1_split_active = True
        self.p1_split_timer = 9.5
        audio.play_sfx("special", volume=0.65)
        self.banner_queue.append(("Eco de Umbrael: ¡3 Tabulas! Halla al real (sombra/parpadeo)", (255, 245, 200)))

    def _spawn_aporia_echo(self, vfx=None):
        self.p1_mirror_active = True
        self.tentacle_list = arcade.SpriteList()
        for ox, oy in ((230.0, 265.0), (SCREEN_WIDTH - 230.0, 265.0)):
            self.tentacle_list.append(DoubtOrb(ox, oy, max_hp=self.doubt_orb_hp, orbit_speed=0.45, orbit_rx=260.0, orbit_ry=125.0))
            if vfx:
                vfx.ring_burst(ox, oy, (255, 118, 214), count=14, speed=150, size=11)
        audio.play_sfx("special", volume=0.65)
        self.banner_queue.append(("Eco de Aporía: ¡ESPEJO ACTIVO (NO golpees a Tabula)! Rompe los 2 Orbes de Duda", (255, 150, 235)))

    # --- Mecánicas Eco Fase 2 (y Rayo en Fase 3) ---
    def _update_ray_ends(self):
        bx, by = self.boss.center_x, self.boss.center_y
        self.ray_ends = [(bx + math.cos(a) * 1300.0, by + math.sin(a) * 1300.0) for a in self.ray_angles]

    def _start_nomos_echo_rays(self, players: arcade.SpriteList, count: int = 2, vfx=None):
        alive = [p for p in players if p.is_alive]
        if alive:
            t = min(alive, key=lambda p: math.hypot(p.center_x - self.boss.center_x, p.center_y - self.boss.center_y))
            self.ray_angle = math.atan2(t.center_y - self.boss.center_y, t.center_x - self.boss.center_x)
        if count == 2:
            self.ray_angles = [self.ray_angle, self.ray_angle + 0.72]
        else:
            self.ray_angles = [self.ray_angle + i * (math.tau / count) for i in range(count)]
        self._update_ray_ends()
        self.ray_state = "aiming"
        self.ray_timer = 1.45
        self.ray_locked = False
        audio.play_sfx("boss_ray", volume=0.6)
        if vfx:
            vfx.ring_burst(self.boss.center_x, self.boss.center_y, (255, 245, 200), count=18, speed=180, size=13)
        self.banner_queue.append(("Eco de Nomos: ¡RAYOS DE SINGULARIDAD MÓVILES — SAL DE LAS LÍNEAS!", arcade.color.YELLOW))

    def _start_aion_echo_ritual(self):
        dirs = ("U", "D", "L", "R")
        seq = []
        for _ in range(3):
            seq.append(random.choice([d for d in dirs if not seq or d != seq[-1]]))
        self.ritual_seq = seq
        self.ritual_step = 0
        self.ritual_timer = self.ritual_step_dur
        self.ritual_active = True
        # Pausar brevemente el agujero negro mientras ocurre la mini-secuencia para que sea justa
        self.black_hole.state = "absent"
        self.black_hole.timer = 7.5
        audio.play_sfx("special", volume=0.65)
        self.banner_queue.append(("Eco de Aión: ¡SIGUE LAS 3 FLECHAS DE LA PARED O EL PULSO TE BORRA!", arcade.color.CYAN))

    # --- Orbes de Memoria (activos en TODAS las fases; en Fases 2 y 3 se mueven por la sala) ---
    def _spawn_memory_fragment(self, players: arcade.SpriteList, vfx=None):
        if len(self.memory_list) >= 2:
            return
        # Elegir ubicación aleatoria evitando el centro del agujero negro o zonas ardientes
        mx, my = random.uniform(130.0, SCREEN_WIDTH - 130.0), random.uniform(110.0, SCREEN_HEIGHT - 135.0)
        for _ in range(14):
            cx = random.uniform(130.0, SCREEN_WIDTH - 130.0)
            cy = random.uniform(110.0, SCREEN_HEIGHT - 135.0)
            bad_bh = (self.black_hole.state != "absent" and math.hypot(cx - self.black_hole.x, cy - self.black_hole.y) < 120.0)
            bad_z = any(z.state != "safe" and math.hypot(cx - z.x, cy - z.y) < (z.radius + 25.0) for z in self.zones)
            if not bad_bh and not bad_z:
                mx, my = cx, cy
                break
        name = MEMORY_NAMES[self.memory_idx % len(MEMORY_NAMES)]
        self.memory_idx += 1
        spd = self._memory_speed_for_phase(self.hp_phase)
        frag = MemoryFragment(mx, my, name, move_speed=spd)
        self.memory_list.append(frag)
        if vfx:
            vfx.ring_burst(mx, my, arcade.color.GOLD, count=16, speed=150, size=11)

    def _update_memory_fragments(self, delta_time: float, players: arcade.SpriteList, vfx=None):
        if not self.memory_orbs_unlocked:
            return
        phase = self.hp_phase
        target_spd = self._memory_speed_for_phase(phase)
        self.memory_spawn_timer -= delta_time
        if self.memory_spawn_timer <= 0:
            self.memory_spawn_timer = 2.5
            self._spawn_memory_fragment(players, vfx=vfx)

        for frag in list(self.memory_list):
            frag.set_speed(target_spd)
            frag.update_fragment(delta_time)
            for p in players:
                if p.is_alive and math.hypot(p.center_x - frag.center_x, p.center_y - frag.center_y) <= 44.0:
                    dur = self._memory_duration_for_phase(phase)
                    mult = self._memory_damage_mult_for_phase(phase)
                    self.memory_buff_timer = dur
                    for ally in players:
                        if ally.is_alive:
                            ally.special_timer = 0.0
                    audio.play_sfx("victory", volume=0.55)
                    if vfx:
                        vfx.ring_burst(frag.center_x, frag.center_y, arcade.color.GOLD, count=24, speed=210, size=14)
                        vfx.spawn_text(f"¡{frag.mem_name} — PEGA AHORA!", p.center_x, p.top + 18, arcade.color.GOLD, 13, lifetime=1.35)
                    self.banner_queue.append((
                        f"¡MEMORIA ACTIVA ({dur:.1f}s · x{mult:.1f} DAÑO)! ¡Ataca a Tabula ahora!",
                        arcade.color.GOLD,
                    ))
                    frag.remove_from_sprite_lists()
                    break

    def _fire_singularity_volley(self, players: arcade.SpriteList, count: int = 5):
        alive = [p for p in players if p.is_alive]
        if not alive:
            return
        t = min(alive, key=lambda p: math.hypot(p.center_x - self.boss.center_x, p.center_y - self.boss.center_y))
        bx, by = self.boss.center_x, self.boss.center_y
        self.boss.facing_right = t.center_x >= bx
        self.boss.trigger_attack_animation(0.20)
        base = math.atan2(t.center_y - by, t.center_x - bx)
        half = (count - 1) / 2.0
        for i in range(count):
            ang = base + (i - half) * 0.24
            self.orb_list.append(
                SingularityOrb(bx, by, bx + math.cos(ang) * 120.0, by + math.sin(ang) * 120.0, speed=self.orb_speed)
            )

    def try_damage_boss(self, element: str, base_damage: int, hit_sprite=None, vfx=None) -> tuple[bool, int, bool]:
        if self.p1_mirror_active:
            self.last_block_label = "¡REFLEJADO!"
            self.p1_pending_reflects = min(3, self.p1_pending_reflects + 1)
            return False, 0, True

        target = hit_sprite if isinstance(hit_sprite, TabulaBody) else self.boss
        if target is None or target not in self.boss_list:
            return False, 0, True

        # REGLA CENTRAL DE TABULA: NO se le puede pegar sin haber desbloqueado y tomado un Orbe de Memoria!
        if not self.memory_orbs_unlocked:
            self.last_block_label = "¡INMORTAL! HABLA CON MNEMOSIEL"
            return False, 0, True

        if self.memory_buff_timer <= 0.0:
            self.last_block_label = "¡TOMA UNA MEMORIA!"
            return False, 0, True

        mult = self._memory_damage_mult_for_phase(self.hp_phase) if target.is_real else 1.5
        died = target.apply_element_hit(element, base_damage, damage_mult=mult)
        dealt = target.last_damage_taken

        if target.is_real:
            new_p = self.hp_phase
            if new_p > self.announced_phase and not died:
                self.announced_phase = new_p
                self._on_phase_transition(new_p, vfx=vfx)
            if died:
                self._clear_all_sub_mechanics()
                self.orb_list.clear()
                self.memory_list.clear()
            return died, dealt, False

        # Clon falso destruido en Fase 1
        if died:
            cx, cy = target.center_x, target.center_y
            if target in self.clones:
                self.clones.remove(target)
            target.remove_from_sprite_lists()
            audio.play_sfx("explosion", volume=0.55)
            if vfx:
                vfx.ring_burst(cx, cy, (255, 245, 200), count=18, speed=170, size=13)
                vfx.spawn_text("¡ESPEJISMO DESTRUIDO!", cx, cy + 26, arcade.color.GOLD, 12)
            if len(self.clones) == 0:
                self.p1_split_active = False
        return False, dealt, False

    def update(self, delta_time: float, players: arcade.SpriteList, wall_list=None, vfx=None, spell_list=None):
        if self.is_defeated:
            return

        self.pulse += delta_time * 6.0
        self.drift_phase += delta_time * 1.1
        if self.ritual_flash > 0:
            self.ritual_flash = max(0.0, self.ritual_flash - delta_time)
        if self.p1_reflect_cd > 0:
            self.p1_reflect_cd = max(0.0, self.p1_reflect_cd - delta_time)
        if self.memory_buff_timer > 0:
            self.memory_buff_timer = max(0.0, self.memory_buff_timer - delta_time)

        # Actualizar cuerpos
        for body in list(self.boss_list):
            if body.update_body(delta_time):
                if body.is_real:
                    self._clear_all_sub_mechanics()
                    self.orb_list.clear()
                    self.memory_list.clear()
                    return
                else:
                    if body in self.clones:
                        self.clones.remove(body)
                    body.remove_from_sprite_lists()

        # Verificar transición de fase por quemadura
        phase = self.hp_phase
        if phase > self.announced_phase:
            self.announced_phase = phase
            self._on_phase_transition(phase, vfx=vfx)

        # Movimiento base de Tabula (se detiene mientras dispara rayos o está dividida)
        if not self.p1_split_active and self.ray_state == "none":
            tx = SCREEN_WIDTH / 2.0 + math.sin(self.drift_phase) * 210.0
            ty = SCREEN_HEIGHT - 135.0 + math.cos(self.drift_phase * 1.4) * 35.0
            self.boss.center_x += (tx - self.boss.center_x) * min(1.0, delta_time * 2.5)
            self.boss.center_y += (ty - self.boss.center_y) * min(1.0, delta_time * 2.5)

        # Orbes de Memoria activos en TODAS las fases (en Fases 2 y 3 se mueven por la sala)
        self._update_memory_fragments(delta_time, players, vfx=vfx)

        # ================== FASE 1 (100% - 66%): UMBRAEL + CINERIS + APORÍA ==================
        if phase == 1:
            if self.p1_mirror_active:
                for orb in list(self.tentacle_list):
                    orb.update_orb(delta_time)
                if len(self.tentacle_list) == 0:
                    self.p1_mirror_active = False
                    audio.play_sfx("door_unlock", volume=0.6)
                    self.banner_queue.append(("¡Espejo roto! Ataca a Tabula", arcade.color.GOLD))
                elif self.p1_pending_reflects > 0 and self.p1_reflect_cd <= 0:
                    self.p1_pending_reflects -= 1
                    self.p1_reflect_cd = 0.28
                    alive = [p for p in players if p.is_alive]
                    if alive:
                        t = min(alive, key=lambda p: math.hypot(p.center_x - self.boss.center_x, p.center_y - self.boss.center_y))
                        self.orb_list.append(
                            SingularityOrb(self.boss.center_x, self.boss.center_y, t.center_x, t.center_y, speed=6.8, kind="reflect")
                        )

            if self.p1_split_active:
                self.p1_split_timer -= delta_time
                if self.p1_split_timer <= 0:
                    # Si sobraron copias al terminar el tiempo, disipan un anillo de orbes instakill
                    for c in list(self.clones):
                        for i in range(6):
                            ang = (i / 6.0) * math.tau
                            self.orb_list.append(SingularityOrb(c.center_x, c.center_y, c.center_x + math.cos(ang) * 100, c.center_y + math.sin(ang) * 100, speed=3.5))
                        c.remove_from_sprite_lists()
                    self.clones.clear()
                    self.p1_split_active = False

            if not self.p1_mirror_active and not self.p1_split_active:
                self.p1_event_timer -= delta_time
                if self.p1_event_timer <= 0:
                    ev = self.p1_event_cycle % 3
                    self.p1_event_cycle += 1
                    self.p1_event_timer = 6.2
                    if ev == 0:
                        self._spawn_cineris_echo()
                    elif ev == 1:
                        self._spawn_umbrael_echo(vfx=vfx)
                    else:
                        self._spawn_aporia_echo(vfx=vfx)

            self.shoot_timer -= delta_time
            if self.shoot_timer <= 0:
                self.shoot_timer = 1.65
                self._fire_singularity_volley(players, count=5)

        # ================== FASE 2 (66% - 33%): NIHIL + NOMOS + AIÓN ==================
        elif phase == 2:
            # 1) Agujero Negro móvil (Eco de Nihil)
            if not self.ritual_active:
                self.black_hole.update(delta_time, players, tier=1, vfx=vfx)
                if self.black_hole.state == "active":
                    for p in players:
                        if not p.is_alive:
                            continue
                        dx = self.black_hole.x - p.center_x
                        dy = self.black_hole.y - p.center_y
                        dist = math.hypot(dx, dy)
                        if dist <= self.black_hole.CORE_KILL_RADIUS:
                            _instakill_player(p, "¡TRAGADO POR LA SINGULARIDAD!", vfx=vfx)
                        elif dist > 1e-3:
                            pull = 148.0 * delta_time
                            p.center_x = max(66.0, min(SCREEN_WIDTH - 66.0, p.center_x + (dx / dist) * pull))
                            p.center_y = max(66.0, min(SCREEN_HEIGHT - 66.0, p.center_y + (dy / dist) * pull))

            # 2) Mini-ritual de 3 flechas (Eco de Aión)
            if self.ritual_active:
                expected = self.ritual_seq[self.ritual_step]
                px_pad, py_pad = PAD_COORDS[expected]
                self.ritual_players_ok = any(
                    p.is_alive and math.hypot(p.center_x - px_pad, p.center_y - py_pad) <= (PAD_RADIUS + PAD_FORGIVENESS)
                    for p in players
                )
                self.ritual_timer -= delta_time
                if self.ritual_timer <= 0:
                    self.ritual_flash = 0.42
                    audio.play_sfx("boss_ray", volume=0.7)
                    for p in players:
                        if not p.is_alive:
                            continue
                        if math.hypot(p.center_x - px_pad, p.center_y - py_pad) > (PAD_RADIUS + PAD_FORGIVENESS):
                            _instakill_player(p, "¡RITUAL FALLADO!", vfx=vfx)
                    self.ritual_step += 1
                    if self.ritual_step >= len(self.ritual_seq):
                        self.ritual_active = False
                        self.banner_queue.append(("¡Ritual superado! Sigue atacando a Tabula", arcade.color.LIME_GREEN))
                    else:
                        self.ritual_timer = self.ritual_step_dur

            # 3) Eventos alternos de Fase 2 (Rayos Dobles de Nomos <-> Mini-Ritual de Aión)
            if self.ray_state == "none" and not self.ritual_active:
                self.p2_event_timer -= delta_time
                if self.p2_event_timer <= 0:
                    if self.p2_event_cycle % 2 == 0:
                        self._start_nomos_echo_rays(players, count=2, vfx=vfx)
                    else:
                        self._start_aion_echo_ritual()
                    self.p2_event_cycle += 1
                    self.p2_event_timer = 5.5

                self.shoot_timer -= delta_time
                if self.shoot_timer <= 0:
                    self.shoot_timer = 1.6
                    self._fire_singularity_volley(players, count=5)

        # ================== FASE 3 (33% - 0%): TABULA RASA (EL GIRO EXTRA) ==================
        else:
            # Borrado blanco progresivo: se disipa mientras tienes un Orbe de Memoria activo!
            target_white = 0.08 if self.memory_buff_timer > 0 else 0.56
            self.whiteout_level += (target_white - self.whiteout_level) * min(1.0, delta_time * 2.2)

            # Sellar habilidades especiales mientras no tengas un Orbe de Memoria activo!
            if self.memory_buff_timer <= 0:
                for p in players:
                    if p.is_alive:
                        p.special_timer = max(p.special_timer, 0.35)

            # Espiral de singularidad blanca + rayos ocasionales
            if self.ray_state == "none":
                self.spiral_tick -= delta_time
                if self.spiral_tick <= 0:
                    self.spiral_tick = 0.28
                    self.spiral_angle = (self.spiral_angle + 0.44) % math.tau
                    bx, by = self.boss.center_x, self.boss.center_y
                    for k in range(3):
                        ang = self.spiral_angle + k * (math.tau / 3.0)
                        self.orb_list.append(SingularityOrb(bx, by, bx + math.cos(ang) * 120.0, by + math.sin(ang) * 120.0, speed=4.4))

                self.p2_event_timer -= delta_time
                if self.p2_event_timer <= 0:
                    self.p2_event_timer = 7.0
                    self._start_nomos_echo_rays(players, count=3, vfx=vfx)

        # --- Actualización compartida de Rayos de Singularidad (Fase 2 y Fase 3) ---
        if self.ray_state == "aiming":
            self.ray_timer -= delta_time
            if self.ray_timer <= 0.60:
                self.ray_locked = True
            if self.ray_timer <= 0:
                self.ray_state = "firing"
                self.ray_timer = 1.55
                audio.play_sfx("explosion", volume=0.8)
                audio.play_sfx("boss_ray", volume=0.8)
                if vfx:
                    vfx.add_shake(9.0, 0.4)
        elif self.ray_state == "firing":
            self.ray_timer -= delta_time
            bx, by = self.boss.center_x, self.boss.center_y
            # Giro lento hacia el jugador
            alive = [p for p in players if p.is_alive]
            if alive and self.ray_angles:
                t = min(alive, key=lambda p: math.hypot(p.center_x - bx, p.center_y - by))
                pang = math.atan2(t.center_y - by, t.center_x - bx)
                diffs = [((pang - ra + math.pi) % math.tau - math.pi) for ra in self.ray_angles]
                cdiff = min(diffs, key=abs)
                step = max(-0.42 * delta_time, min(0.42 * delta_time, cdiff))
                self.ray_angles = [a + step for a in self.ray_angles]
                self._update_ray_ends()
            for p in players:
                if not p.is_alive:
                    continue
                if any(_point_to_segment_distance(p.center_x, p.center_y, bx, by, ex, ey) <= (self.RAY_HALF_WIDTH + 4.0) for ex, ey in self.ray_ends):
                    _instakill_player(p, "¡DESINTEGRADO POR TABULA!", vfx=vfx)
            if self.ray_timer <= 0:
                self.ray_state = "none"

        # --- Zonas del suelo (Fase 1) ---
        for z in list(self.zones):
            z.update(delta_time, players, vfx=vfx)
            if z.finished:
                self.zones.remove(z)

        # --- Contacto directo con Tabula -> INSTAKILL ---
        for p in players:
            if p.is_alive and arcade.check_for_collision_with_list(p, self.boss_list):
                _instakill_player(p, "¡BORRADO POR CONTACTO!", vfx=vfx)

        # --- Proyectiles de Singularidad -> INSTAKILL ---
        self.orb_list.update(delta_time)
        for orb in list(self.orb_list):
            out = (
                orb.center_x < 24 or orb.center_x > SCREEN_WIDTH - 24
                or orb.center_y < 24 or orb.center_y > SCREEN_HEIGHT - 24
            )
            if out or (wall_list is not None and arcade.check_for_collision_with_list(orb, wall_list)):
                orb.remove_from_sprite_lists()
                continue
            for p in players:
                if p.is_alive and arcade.check_for_collision(orb, p):
                    _instakill_player(p, "¡BORRADO POR LA SINGULARIDAD!", vfx=vfx)
                    orb.remove_from_sprite_lists()
                    break

    def draw(self):
        bx, by = self.boss.center_x, self.boss.center_y
        phase = self.hp_phase

        # 1) Zonas de suelo (Fase 1)
        for z in self.zones:
            z.draw()

        # 2) Agujero negro (Fase 2)
        if phase == 2:
            self.black_hole.draw()

        # 3) Plataformas y pared del mini-ritual de Aión (Fase 2)
        if self.ritual_active:
            expected = self.ritual_seq[self.ritual_step] if self.ritual_step < len(self.ritual_seq) else None
            for d, (px, py) in PAD_COORDS.items():
                ok_col = arcade.color.LIME_GREEN if (d == expected and self.ritual_players_ok) else (120, 235, 255, 200)
                arcade.draw_circle_filled(px, py, PAD_RADIUS, (24, 58, 76, 95))
                arcade.draw_circle_outline(px, py, PAD_RADIUS, ok_col, 2.5)
                draw_arrow_icon(px, py, d, 18.0, ok_col)

            # Panel de 3 flechas en la pared norte
            panel_w, panel_h = 260, 56
            pl, pb = SCREEN_WIDTH / 2.0 - panel_w / 2.0, 434.0
            arcade.draw_lbwh_rectangle_filled(pl, pb, panel_w, panel_h, (14, 24, 34, 235))
            arcade.draw_lbwh_rectangle_outline(pl, pb, panel_w, panel_h, arcade.color.CYAN, 2.2)
            self.wall_header.draw()
            for idx, d in enumerate(self.ritual_seq):
                cx = SCREEN_WIDTH / 2.0 + (idx - 1) * 60.0
                cy = pb + 21.0
                is_done = idx < self.ritual_step
                is_act = idx == self.ritual_step
                col = arcade.color.LIME_GREEN if is_done else (arcade.color.GOLD if is_act else (150, 235, 255, 220))
                arcade.draw_lbwh_rectangle_outline(cx - 21, cy - 15, 42, 30, col, 2.4 if is_act else 1.4)
                draw_arrow_icon(cx, cy, d, 11.0 if is_act else 9.0, col)
                if is_act:
                    tr = max(0.0, min(1.0, self.ritual_timer / self.ritual_step_dur))
                    arcade.draw_lbwh_rectangle_filled(cx - 21, cy - 19, 42 * tr, 3.5, arcade.color.RED_ORANGE if tr < 0.3 else arcade.color.GOLD)

        if self.ritual_flash > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (190, 250, 255, int(115 * (self.ritual_flash / 0.42))))

        # 4) Rayos de Singularidad (Fase 2 y Fase 3)
        if self.ray_state == "aiming":
            col = (255, 65, 35, 105) if self.ray_locked else (255, 235, 140, 80)
            for ex, ey in self.ray_ends:
                draw_wide_beam_quad(bx, by, ex, ey, self.RAY_HALF_WIDTH, col)
                arcade.draw_line(bx, by, ex, ey, (255, 255, 235, 220), 2.5)
            self.warn_label.text = f"¡RAYOS DE SINGULARIDAD EN {max(0.0, self.ray_timer):.1f}s! ¡SAL DE LAS LÍNEAS!"
            self.warn_label.draw()
        elif self.ray_state == "firing":
            for ex, ey in self.ray_ends:
                draw_wide_beam_quad(bx, by, ex, ey, self.RAY_HALF_WIDTH + 8.0, (255, 215, 95, 130))
                draw_wide_beam_quad(bx, by, ex, ey, self.RAY_HALF_WIDTH, (255, 248, 215, 235))
                draw_wide_beam_quad(bx, by, ex, ey, self.RAY_HALF_WIDTH * 0.5, (255, 255, 255, 255))

        # 5) Orbes de Duda (Eco de Aporía)
        if self.p1_mirror_active:
            for orb in self.tentacle_list:
                arcade.draw_line(bx, by, orb.center_x, orb.center_y, (255, 165, 240, 155), 2.5)
            self.tentacle_list.draw()
            for orb in self.tentacle_list:
                orb.draw_hp_bar()

        # 6) Orbes de Memoria (activos en TODAS las fases; en Fases 2 y 3 se mueven!)
        if len(self.memory_list) > 0:
            self.memory_list.draw()
            for frag in self.memory_list:
                frag.draw_overlay()

        # 7) Tabula (y copias si está en Eco de Umbrael)
        if not self.is_defeated:
            for b in self.boss_list:
                b.draw_shadow()
            self.boss_list.draw()
            for b in self.boss_list:
                if b.is_flickering:
                    arcade.draw_circle_outline(b.center_x, b.center_y, 56, (255, 245, 200, 95), 1.8)
                if self.p1_split_active:
                    b.draw_overhead_bar()
                b.draw_status_overlay()

            # Aura / Espejo / Escudo Invulnerable hasta recoger un Orbe de Memoria
            if self.p1_mirror_active:
                r = 78.0
                pts = [(bx, by + r), (bx + r, by), (bx, by - r), (bx - r, by)]
                arcade.draw_polygon_filled(pts, (255, 140, 235, 50))
                arcade.draw_polygon_outline(pts, (255, 230, 255, 250), 3.5)
            elif self.memory_buff_timer <= 0.0:
                # Invulnerable: barrera blanca sellada (toma un Orbe de Memoria para romperla!)
                arcade.draw_circle_filled(bx, by, 76.0, (255, 255, 255, 52))
                arcade.draw_circle_outline(bx, by, 76.0 + 3.0 * math.sin(self.pulse), (255, 255, 240, 245), 4.0)
            else:
                # Vulnerable gracias al Orbe de Memoria activo!
                arcade.draw_circle_outline(bx, by, 74.0 + 4.0 * math.sin(self.pulse), arcade.color.LIME_GREEN, 3.5)

        # 8) Proyectiles
        self.orb_list.draw()

        # 9) Resplandor blanco progresivo de TABULA RASA (Fase 3)
        if phase == 3 and self.whiteout_level > 0.02:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (255, 252, 245, int(190 * self.whiteout_level)))

        # 10) Barra de vida monumental de Tabula (6000 HP) con marcas 33% / 66%
        if not self.is_defeated:
            bar_w = 500
            bar_h = 17
            left = SCREEN_WIDTH / 2 - bar_w / 2
            bottom = 14
            ratio = max(0.0, self.boss.hp / max(1, self.boss.max_hp))
            accent = tuple(self.boss_info["door_accent"])

            arcade.draw_lbwh_rectangle_filled(left - 6, bottom - 4, bar_w + 12, bar_h + 26, (18, 16, 26, 230))
            arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w, bar_h, (48, 22, 34))
            bar_col = arcade.color.GOLD if self.memory_buff_timer > 0 else accent
            arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w * ratio, bar_h, bar_col)
            for frac in (1.0 / 3.0, 2.0 / 3.0):
                mx = left + bar_w * frac
                arcade.draw_line(mx, bottom, mx, bottom + bar_h, (20, 16, 28, 225), 2.0)
            arcade.draw_lbwh_rectangle_outline(left, bottom, bar_w, bar_h, arcade.color.WHITE, 2)
            self.boss_title_label.text = f"JEFE FINAL — TABULA (FASE {phase}/3 · {self.boss.hp}/{self.boss.max_hp})"
            self.boss_title_label.draw()

            if not self.memory_orbs_unlocked:
                self.phase_label.text = "¡TABULA ES INMORTAL! Sal por la puerta SUR y cumple la misión de Mnemosiel"
                self.phase_label.color = arcade.color.RED_ORANGE
            elif self.memory_buff_timer > 0:
                mult = self._memory_damage_mult_for_phase(phase)
                self.phase_label.text = (
                    f"FASE {phase}/3 · ¡MEMORIA ACTIVA ({self.memory_buff_timer:.1f}s · x{mult:.1f}) — ¡PEGA A TABULA AHORA!"
                )
                self.phase_label.color = arcade.color.LIME_GREEN
            elif phase == 1:
                self.phase_label.text = "FASE 1/3 · INVULNERABLE — ¡Toma un ORBE DE MEMORIA dorado para poder pegarle!"
                self.phase_label.color = accent
            elif phase == 2:
                self.phase_label.text = "FASE 2/3 · INVULNERABLE — ¡Atrapa un ORBE DE MEMORIA en movimiento para pegarle!"
                self.phase_label.color = arcade.color.CYAN
            else:
                self.phase_label.text = "FASE 3/3 (TABULA RASA) · INVULNERABLE y especial sellada — ¡Atrapa un ORBE DE MEMORIA veloz!"
                self.phase_label.color = arcade.color.RED_ORANGE
            self.phase_label.draw()

    def to_net_dict(self) -> dict:
        return {
            "kind": "tabula",
            "bid": self.boss_info["boss_id"],
            "title": f"JEFE FINAL — TABULA (FASE {self.hp_phase}/3 · {self.boss.hp}/{self.boss.max_hp})",
            "col": list(self.boss_info["door_accent"]),
            "x": round(self.boss.center_x, 1),
            "y": round(self.boss.center_y, 1),
            "hp": self.boss.hp,
            "mhp": self.boss.max_hp,
            "ph": self.hp_phase,
            "split": self.p1_split_active,
            "mir": self.p1_mirror_active,
            "wo": round(self.whiteout_level, 2),
            "mb": round(self.memory_buff_timer, 1),
            "mu": self.memory_orbs_unlocked,
            "bodies": [
                {"x": round(b.center_x, 1), "y": round(b.center_y, 1), "fr": b.facing_right, "a": int(b.alpha), "sh": b.has_shadow, "hp": b.hp, "mhp": b.max_hp}
                for b in self.boss_list
            ],
            "zones": [{"x": round(z.x, 1), "y": round(z.y, 1), "r": z.radius, "st": z.state, "p": round(z.progress, 2)} for z in self.zones],
            "dorbs": [{"x": round(o.center_x, 1), "y": round(o.center_y, 1), "hp": o.hp, "mhp": o.max_hp} for o in self.tentacle_list],
            "mems": [{"x": round(m.center_x, 1), "y": round(m.center_y, 1), "n": m.mem_name} for m in self.memory_list],
            "bh": {"st": self.black_hole.state, "x": round(self.black_hole.x, 1), "y": round(self.black_hole.y, 1), "p": round(self.black_hole.progress, 2)} if self.hp_phase == 2 else None,
            "rst": self.ray_state,
            "rl": self.ray_locked,
            "rays": [[round(ex, 1), round(ey, 1)] for ex, ey in self.ray_ends] if self.ray_state != "none" else [],
            "rit": {"act": self.ritual_active, "seq": list(self.ritual_seq), "st": self.ritual_step, "ok": self.ritual_players_ok},
            "orbs": [{"x": round(o.center_x, 1), "y": round(o.center_y, 1), "a": round(o.angle, 1), "k": o.kind} for o in self.orb_list],
        }
