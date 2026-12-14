import math
import random
import arcade
from PIL import Image, ImageDraw
from src.audio import audio
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, get_stage_boss_info
from src.entities.bosses.base import BaseBossEncounter
from src.graphics.animation import AnimatedSprite

_AION_TEX_CACHE: dict[str, arcade.Texture] = {}

# Anclajes elípticos alrededor de Aión (distancias calibradas para que incluso las fases más rápidas sean 100% alcanzables)
CENTER_X = SCREEN_WIDTH / 2.0
CENTER_Y = 252.0
ORBIT_RX = 185.0
ORBIT_RY = 120.0

PAD_COORDS: dict[str, tuple[float, float]] = {
    "U": (CENTER_X, CENTER_Y + ORBIT_RY),
    "D": (CENTER_X, CENTER_Y - ORBIT_RY),
    "L": (CENTER_X - ORBIT_RX, CENTER_Y),
    "R": (CENTER_X + ORBIT_RX, CENTER_Y),
}
BASE_SLOT_ANGLES: dict[str, float] = {
    "U": math.pi / 2.0,
    "R": 0.0,
    "D": -math.pi / 2.0,
    "L": math.pi,
}
PAD_RADIUS = 54.0
PAD_FORGIVENESS = 16.0  # Margen amable al pisar el borde de la plataforma


def draw_arrow_icon(cx: float, cy: float, direction: str, size: float, color):
    """Dibuja una flecha vectorial nítida (U/D/L/R) sin depender de fuentes Unicode."""
    s = size
    # Polígono de flecha apuntando hacia ARRIBA (U) en coordenadas locales
    base_pts = [
        (0.0, s),
        (s * 0.78, s * 0.12),
        (s * 0.30, s * 0.12),
        (s * 0.30, -s * 0.88),
        (-s * 0.30, -s * 0.88),
        (-s * 0.30, s * 0.12),
        (-s * 0.78, s * 0.12),
    ]
    if direction == "U":
        rot = 0.0
    elif direction == "R":
        rot = -math.pi / 2.0
    elif direction == "D":
        rot = math.pi
    else:  # "L"
        rot = math.pi / 2.0

    cos_r = math.cos(rot)
    sin_r = math.sin(rot)
    pts = [(cx + px * cos_r - py * sin_r, cy + px * sin_r + py * cos_r) for px, py in base_pts]
    arcade.draw_polygon_filled(pts, color)


def get_loop_door_texture() -> arcade.Texture:
    """Textura de la Puerta del Retorno que reinicia el bucle hasta el ciclo 7."""
    key = "aion_loop_door"
    if key in _AION_TEX_CACHE:
        return _AION_TEX_CACHE[key]

    w, h = 110, 56
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((3, 3, w - 3, h - 3), radius=14, fill=(18, 52, 72, 245), outline=(96, 236, 245, 255), width=4)
    d.rounded_rectangle((12, 10, w - 12, h - 10), radius=10, fill=(38, 128, 165, 225), outline=(255, 230, 130, 245), width=2)
    # Símbolo circular de eterno retorno en el centro
    cx, cy = w // 2, h // 2
    d.ellipse((cx - 14, cy - 14, cx + 14, cy + 14), outline=(255, 245, 200, 255), width=3)
    d.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=(255, 255, 255, 255))

    tex = arcade.Texture(name=key, image=img)
    _AION_TEX_CACHE[key] = tex
    return tex


class AionBody(AnimatedSprite):
    """Cuerpo del púlsar Aión (baja vida en cada ciclo para ser rápido de vencer tras superar el ritual)."""

    def __init__(self, stage: int, max_hp: int):
        super().__init__(
            sprite_dir="assets/sprites/boss",
            display_size=108,
            hitbox_size=76,
            fallback_color=(96, 236, 245),
        )
        self.stage = stage
        self.boss_info = get_stage_boss_info(stage)
        self.center_x = SCREEN_WIDTH / 2.0
        self.center_y = 252.0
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

    def reset_for_new_loop(self):
        self.hp = self.max_hp
        self.status = None
        self.status_timer = 0.0
        self.reaction_text = ""
        self.reaction_timer = 0.0
        self.center_x = SCREEN_WIDTH / 2.0
        self.center_y = 252.0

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

    def draw_status_overlay(self):
        text = self.reaction_text if self.reaction_timer > 0 else (f"[{self.status.upper()}]" if self.status else "")
        if text:
            self.status_label.text = text
            self.status_label.x = self.center_x
            self.status_label.y = self.bottom - 18
            self.status_label.draw()


class AionEncounter(BaseBossEncounter):
    """Stage 3 — Aión, el Púlsar del Retorno (secuencia de flechas en la pared + pulso instakill + 7 bucles)."""

    TOTAL_LOOPS = 7
    LOOP_DOOR_POS = (SCREEN_WIDTH / 2.0, SCREEN_HEIGHT - 68.0)

    def __init__(self, stage: int = 3, num_players: int = 1):
        super().__init__(stage=stage, num_players=num_players)
        coop = self.scaling["coop"]
        # Jefe intencionalmente fácil de derrotar en cada ciclo tras superar la secuencia de flechas
        cycle_hp = max(130, int(round(150 * coop)))

        self.boss = AionBody(stage=stage, max_hp=cycle_hp)
        self.boss_list = arcade.SpriteList()
        self.boss_list.append(self.boss)

        self.loop_index = 1  # 1..7
        self.encounter_completed = False

        # Fases por ciclo: "preview" -> "dance" -> "vulnerable" -> "loop_door" (o victoria si ciclo == 7)
        self.phase = "preview"
        self.sequence: list[str] = []
        self.step_index = 0
        self.step_duration = 2.45
        self.phase_timer = 2.0

        self.pulse_angle = 0.0
        self.pulse_flash = 0.0
        self.loop_transition_flash = 0.0
        self.players_on_target: set[int] = set()
        self.loop_door_counts = (0, 1)

        # Posiciones dinámicas de las 4 plataformas direccionales (estáticas -> barajadas -> orbitando)
        self.pad_base_angles: dict[str, float] = dict(BASE_SLOT_ANGLES)
        self.pad_orbit_offset = 0.0
        self.pad_orbit_speed = 0.0
        self.pad_orbit_dir = 1.0
        self.pad_positions: dict[str, tuple[float, float]] = dict(PAD_COORDS)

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
        self.status_hint_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            56,
            accent,
            10,
            anchor_x="center",
            bold=True,
        )
        self.wall_header_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            476,
            accent,
            9,
            anchor_x="center",
            bold=True,
        )
        self.loop_door_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 108,
            accent,
            11,
            anchor_x="center",
            bold=True,
        )

        self._setup_loop_sequence()

    @property
    def is_defeated(self) -> bool:
        return self.encounter_completed

    @property
    def is_shielded(self) -> bool:
        return self.phase != "vulnerable"

    def _sequence_length_for_loop(self, loop_num: int) -> int:
        if loop_num <= 2:
            return 3
        if loop_num <= 4:
            return 4
        if loop_num <= 6:
            return 5
        return 6

    def _step_time_for_loop(self, loop_num: int) -> float:
        # Cada ciclo acelera el ritmo progresivamente (Ciclo 1: 2.45s -> Ciclo 7: 1.45s)
        schedule = [2.45, 2.15, 1.95, 1.78, 1.65, 1.54, 1.45]
        idx = max(0, min(len(schedule) - 1, loop_num - 1))
        return schedule[idx]

    def _shuffle_pad_slots(self, vfx=None):
        """Reubica las 4 flechas en posiciones distintas alrededor de Aión."""
        dirs = list(BASE_SLOT_ANGLES.keys())
        angles = list(BASE_SLOT_ANGLES.values())
        # Garantizar que realmente cambien de lugar respecto a su disposición anterior
        prev = dict(self.pad_base_angles)
        for _ in range(12):
            random.shuffle(angles)
            cand = dict(zip(dirs, angles))
            if any(abs(cand[d] - prev[d]) > 0.1 for d in dirs):
                self.pad_base_angles = cand
                break
        self._update_pad_positions()
        if vfx:
            for px, py in self.pad_positions.values():
                vfx.ring_burst(px, py, (96, 236, 245), count=8, speed=110, size=8)

    def _update_pad_positions(self):
        for d, base_ang in self.pad_base_angles.items():
            ang = base_ang + self.pad_orbit_offset
            px = CENTER_X + math.cos(ang) * ORBIT_RX
            py = CENTER_Y + math.sin(ang) * ORBIT_RY
            self.pad_positions[d] = (px, py)

    def _setup_loop_sequence(self, vfx=None):
        length = self._sequence_length_for_loop(self.loop_index)
        dirs = ("U", "D", "L", "R")
        seq: list[str] = []
        for _ in range(length):
            choices = [d for d in dirs if not seq or d != seq[-1]]
            seq.append(random.choice(choices))

        self.sequence = seq
        self.step_index = 0
        self.step_duration = self._step_time_for_loop(self.loop_index)
        self.phase = "preview"
        self.phase_timer = 2.0 if self.loop_index <= 4 else 1.75
        self.players_on_target.clear()

        # Escalado de mecánica de las flechas según el ciclo:
        # Ciclos 1-2: posiciones clásicas fijas, ritmo creciente
        # Ciclos 3-4: las flechas cambian de lugar al inicio del ciclo (más rápido en el 4)
        # Ciclos 5-7: las flechas giran en constante movimiento (más rápido cada ciclo; en 6-7 invierten giro)
        self.pad_orbit_offset = 0.0
        self.pad_orbit_dir = 1.0 if (self.loop_index % 2 == 1) else -1.0
        if self.loop_index <= 2:
            self.pad_base_angles = dict(BASE_SLOT_ANGLES)
            self.pad_orbit_speed = 0.0
            self._update_pad_positions()
            extra_hint = "¡Sigue las flechas de la pared antes del pulso!"
        elif self.loop_index in (3, 4):
            self.pad_orbit_speed = 0.0
            self._shuffle_pad_slots(vfx=vfx)
            extra_hint = "¡Las flechas cambiaron de lugar! Ubícalas bien antes de correr"
        elif self.loop_index == 5:
            self.pad_orbit_speed = 0.62
            self._shuffle_pad_slots(vfx=vfx)
            extra_hint = "¡Las flechas ahora se MUEVEN sin parar! Síguelas en órbita"
        elif self.loop_index == 6:
            self.pad_orbit_speed = 0.84
            self._shuffle_pad_slots(vfx=vfx)
            extra_hint = "¡Órbita rápida con cambios de dirección! No pierdas el ritmo"
        else:  # Ciclo 7
            self.pad_orbit_speed = 1.02
            self._shuffle_pad_slots(vfx=vfx)
            extra_hint = "¡CICLO FINAL 7/7! Órbita frenética — ¡demuestra tu perseverancia!"

        self.boss.reset_for_new_loop()
        self.boss_list = arcade.SpriteList()
        self.boss_list.append(self.boss)

        self.banner_queue.append((
            f"CICLO {self.loop_index} / {self.TOTAL_LOOPS} — {extra_hint}",
            tuple(self.boss_info["door_accent"]),
        ))

    def _player_on_direction(self, player, direction: str) -> bool:
        px, py = self.pad_positions[direction]
        return math.hypot(player.center_x - px, player.center_y - py) <= (PAD_RADIUS + PAD_FORGIVENESS)

    def _resolve_pulsar_step(self, players: arcade.SpriteList, vfx=None):
        """Dispara el pulso del púlsar: mata al instante SOLO a los jugadores fuera de la flecha correcta."""
        expected_dir = self.sequence[self.step_index]
        self.pulse_flash = 0.48
        audio.play_sfx("boss_ray", volume=0.7)
        if vfx:
            vfx.add_shake(7.5, 0.24)
            vfx.ring_burst(self.boss.center_x, self.boss.center_y, (96, 236, 245), count=22, speed=240, size=14)

        for p in players:
            if not p.is_alive:
                continue
            if self._player_on_direction(p, expected_dir):
                if vfx:
                    vfx.ring_burst(p.center_x, p.center_y, arcade.color.LIME_GREEN, count=10, speed=120, size=9)
                    vfx.spawn_text("¡RITMO OK!", p.center_x, p.top + 14, arcade.color.LIME_GREEN, 11)
            else:
                # Instakill a quien no siguió correctamente la secuencia
                p.invuln_timer = 0.0
                p.take_damage(9999, source="instakill")
                audio.play_sfx("explosion", volume=0.75)
                if vfx:
                    vfx.ring_burst(p.center_x, p.center_y, arcade.color.RED_ORANGE, count=22, speed=210, size=14)
                    vfx.spawn_text("¡SECUENCIA FALLADA!", p.center_x, p.top + 16, arcade.color.RED_ORANGE, 13, lifetime=1.4)

        self.step_index += 1
        if self.step_index >= len(self.sequence):
            # Secuencia completada: Aión pierde su escudo y es fácil de derrotar
            self.phase = "vulnerable"
            self.phase_timer = 14.0
            audio.play_sfx("door_unlock", volume=0.6)
            self.banner_queue.append((
                f"¡Secuencia superada! Destruye a Aión (Ciclo {self.loop_index}/{self.TOTAL_LOOPS})",
                arcade.color.GOLD,
            ))
        else:
            self.phase_timer = self.step_duration
            # Ciclos 6 y 7: la órbita invierte dirección tras cada pulso
            if self.loop_index >= 6:
                self.pad_orbit_dir *= -1.0

    def _on_cycle_boss_defeated(self, vfx=None):
        """Maneja la derrota de Aión en el ciclo actual (ciclos 1..6 abren puerta del bucle; ciclo 7 gana)."""
        if self.loop_index >= self.TOTAL_LOOPS:
            self.encounter_completed = True
            self.boss_list = arcade.SpriteList()
            audio.play_sfx("victory", volume=0.75)
            if vfx:
                vfx.ring_burst(self.boss.center_x, self.boss.center_y, (96, 236, 245), count=34, speed=260, size=18)
                vfx.ring_burst(self.boss.center_x, self.boss.center_y, arcade.color.GOLD, count=28, speed=210, size=15)
                vfx.add_shake(9.0, 0.35)
            self.banner_queue.append((
                "¡BUCLE ROTO (7/7)! Tu perseverancia venció al Eterno Retorno",
                arcade.color.GOLD,
            ))
            return

        # Ciclos 1..6: abrir la Puerta del Retorno para repetir el bucle
        self.phase = "loop_door"
        self.boss_list = arcade.SpriteList()
        audio.play_sfx("door_unlock", volume=0.65)
        if vfx:
            vfx.ring_burst(self.boss.center_x, self.boss.center_y, (96, 236, 245), count=22, speed=190, size=14)
            vfx.ring_burst(self.LOOP_DOOR_POS[0], self.LOOP_DOOR_POS[1], arcade.color.GOLD, count=18, speed=160, size=12)
        self.banner_queue.append((
            f"¡Ciclo {self.loop_index}/{self.TOTAL_LOOPS} vencido! Cruza la puerta... el bucle continúa",
            tuple(self.boss_info["door_accent"]),
        ))

    def _advance_loop(self, players: arcade.SpriteList, vfx=None):
        """Reinicia la sala al siguiente ciclo (hasta el 7) reposicionando a todos en la entrada sur."""
        self.loop_index += 1
        self.loop_transition_flash = 0.85
        audio.play_sfx("special", volume=0.6)

        for idx, p in enumerate(players):
            # En cooperativo, revivir aliados caídos al cruzar la puerta del siguiente ciclo
            if not p.is_alive:
                p.hp = max(1, int(p.max_hp * 0.4))
                p.alpha = 255
            p.center_x = SCREEN_WIDTH / 2.0 + (idx - (len(players) - 1) / 2.0) * 34.0
            p.center_y = 104.0
            p.invuln_timer = 0.6

        if vfx:
            vfx.ring_burst(SCREEN_WIDTH / 2.0, 252.0, (96, 236, 245), count=24, speed=210, size=14)
        self._setup_loop_sequence(vfx=vfx)

    def try_damage_boss(self, element: str, base_damage: int, hit_sprite=None, vfx=None) -> tuple[bool, int, bool]:
        if self.phase != "vulnerable":
            return False, 0, True
        died = self.boss.apply_element_hit(element, base_damage)
        dealt = self.boss.last_damage_taken
        if died:
            self._on_cycle_boss_defeated(vfx=vfx)
        return self.encounter_completed, dealt, False

    def update(self, delta_time: float, players: arcade.SpriteList, wall_list=None, vfx=None, spell_list=None):
        if self.encounter_completed:
            return

        self.pulse_angle = (self.pulse_angle + delta_time * 1.65) % math.tau
        if self.pulse_flash > 0:
            self.pulse_flash = max(0.0, self.pulse_flash - delta_time)
        if self.loop_transition_flash > 0:
            self.loop_transition_flash = max(0.0, self.loop_transition_flash - delta_time)

        # Ciclos 5..7: las flechas giran en constante movimiento alrededor de Aión
        if self.phase in ("preview", "dance") and self.pad_orbit_speed > 0.0:
            self.pad_orbit_offset = (self.pad_orbit_offset + self.pad_orbit_dir * self.pad_orbit_speed * delta_time) % math.tau
            self._update_pad_positions()

        if self.phase == "loop_door":
            alive = [p for p in players if p.is_alive]
            dx_door, dy_door = self.LOOP_DOOR_POS
            inside = sum(1 for p in alive if math.hypot(p.center_x - dx_door, p.center_y - dy_door) <= 64.0)
            self.loop_door_counts = (inside, len(alive))
            if alive and inside == len(alive):
                self._advance_loop(players, vfx=vfx)
            return

        # Actualizar animación y estado elemental de Aión
        if self.boss.update_status(delta_time):
            if self.phase == "vulnerable":
                self._on_cycle_boss_defeated(vfx=vfx)
                return
            else:
                self.boss.hp = max(1, self.boss.hp)

        self.phase_timer -= delta_time
        if self.phase == "preview":
            if self.phase_timer <= 0:
                self.phase = "dance"
                self.phase_timer = self.step_duration
        elif self.phase == "dance":
            expected_dir = self.sequence[self.step_index]
            self.players_on_target = {
                p.player_id for p in players if p.is_alive and self._player_on_direction(p, expected_dir)
            }
            if self.phase_timer <= 0:
                self._resolve_pulsar_step(players, vfx=vfx)
        elif self.phase == "vulnerable":
            # Si tardan demasiado en matarlo, reinicia otra secuencia del mismo ciclo
            if self.phase_timer <= 0:
                self._setup_loop_sequence()

    def _draw_wall_arrow_panel(self):
        """Dibuja la secuencia de flechas grabada sobre la pared norte del salón."""
        count = len(self.sequence)
        if count == 0:
            return
        slot_w = 50
        gap = 10
        total_w = count * slot_w + (count - 1) * gap
        panel_w = max(310, total_w + 48)
        panel_h = 56
        left = SCREEN_WIDTH / 2.0 - panel_w / 2.0
        bottom = 434.0
        accent = tuple(self.boss_info["door_accent"])

        arcade.draw_lbwh_rectangle_filled(left, bottom, panel_w, panel_h, (14, 24, 34, 232))
        arcade.draw_lbwh_rectangle_outline(left, bottom, panel_w, panel_h, accent, 2.2)

        self.wall_header_label.text = f"PARED DEL ETERNO RETORNO · CICLO {self.loop_index} / {self.TOTAL_LOOPS}"
        self.wall_header_label.y = bottom + panel_h - 14
        self.wall_header_label.draw()

        start_x = SCREEN_WIDTH / 2.0 - total_w / 2.0 + slot_w / 2.0
        cy = bottom + 21.0

        for idx, direction in enumerate(self.sequence):
            cx = start_x + idx * (slot_w + gap)
            is_done = (self.phase == "vulnerable") or (self.phase == "dance" and idx < self.step_index)
            is_active = (self.phase == "dance" and idx == self.step_index)

            if is_done:
                box_fill = (24, 78, 52, 235)
                box_border = arcade.color.LIME_GREEN
                arrow_col = arcade.color.LIME_GREEN
            elif is_active:
                box_fill = (42, 92, 118, 245)
                box_border = arcade.color.GOLD
                arrow_col = arcade.color.GOLD
            else:
                box_fill = (22, 34, 48, 220)
                box_border = (85, 165, 185, 200)
                arrow_col = (145, 235, 245, 230)

            arcade.draw_lbwh_rectangle_filled(cx - 21, cy - 15, 42, 30, box_fill)
            arcade.draw_lbwh_rectangle_outline(cx - 21, cy - 15, 42, 30, box_border, 2.4 if is_active else 1.4)
            draw_arrow_icon(cx, cy, direction, 11.5 if is_active else 9.5, arrow_col)

            # Barra de tiempo del paso activo justo debajo de la flecha en la pared
            if is_active:
                ratio = max(0.0, min(1.0, self.phase_timer / max(0.01, self.step_duration)))
                bar_col = arcade.color.RED_ORANGE if ratio < 0.30 else arcade.color.GOLD
                arcade.draw_lbwh_rectangle_filled(cx - 21, cy - 19, 42 * ratio, 3.5, bar_col)

    def _draw_floor_pads(self):
        """Dibuja las 4 plataformas direccionales (↑ ↓ ← →) en sus posiciones actuales (fijas, barajadas u orbitando)."""
        active_dir = self.sequence[self.step_index] if (self.phase == "dance" and self.step_index < len(self.sequence)) else None
        any_player_correct = bool(self.players_on_target)

        # En ciclos 5..7 dibujar la pista elíptica de órbita para que el movimiento sea fácil de anticipar
        if self.pad_orbit_speed > 0.0:
            arcade.draw_ellipse_outline(CENTER_X, CENTER_Y, ORBIT_RX * 2.0, ORBIT_RY * 2.0, (96, 236, 245, 55), 2.0)

        for direction, (px, py) in self.pad_positions.items():
            # Solo se ilumina en verde si el jugador está pisando la dirección correcta (la pared da la pista!)
            if direction == active_dir and any_player_correct:
                fill = (32, 138, 86, 120)
                border = arcade.color.LIME_GREEN
                arrow_col = arcade.color.LIME_GREEN
            else:
                fill = (24, 58, 76, 85)
                border = (96, 210, 230, 190)
                arrow_col = (150, 236, 248, 215)

            arcade.draw_circle_filled(px, py, PAD_RADIUS, fill)
            arcade.draw_circle_outline(px, py, PAD_RADIUS, border, 2.5)
            arcade.draw_circle_outline(px, py, PAD_RADIUS - 8, (border[0], border[1], border[2], 100), 1.2)
            draw_arrow_icon(px, py, direction, 18.0, arrow_col)

    def draw(self):
        # 1) Plataformas direccionales en el suelo (mientras Aión esté en combate)
        if self.phase != "loop_door":
            self._draw_floor_pads()

        # 2) Rayos giratorios decorativos del Púlsar y destello del Pulso Instakill
        if self.phase != "loop_door" and not self.encounter_completed:
            bx, by = self.boss.center_x, self.boss.center_y
            # Haces sutiles de púlsar girando
            for k in (0, 1):
                ang = self.pulse_angle + k * math.pi
                ex = bx + math.cos(ang) * 460.0
                ey = by + math.sin(ang) * 460.0
                arcade.draw_line(bx, by, ex, ey, (96, 236, 245, 38), 10)

            if self.pulse_flash > 0:
                ratio = self.pulse_flash / 0.48
                arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (85, 225, 245, int(110 * ratio)))
                for i in range(8):
                    ang = self.pulse_angle + (i / 8.0) * math.tau
                    arcade.draw_line(
                        bx, by,
                        bx + math.cos(ang) * 650.0,
                        by + math.sin(ang) * 650.0,
                        (220, 252, 255, int(235 * ratio)),
                        max(2.0, 8.0 * ratio),
                    )

            # Sombra + Cuerpo de Aión + Escudo del púlsar durante la secuencia
            arcade.draw_ellipse_filled(bx, by - 44, 82, 22, (8, 16, 24, 155))
            self.boss_list.draw()
            if self.is_shielded:
                r = 62.0 + 3.0 * math.sin(self.pulse_angle * 4.0)
                arcade.draw_circle_filled(bx, by, r, (50, 195, 225, 42))
                arcade.draw_circle_outline(bx, by, r, (125, 245, 255, 225), 3.0)
            self.boss.draw_status_overlay()

            # Panel de flechas en la pared norte
            self._draw_wall_arrow_panel()

        # 3) Puerta del Retorno (ciclos 1..6 tras matar a Aión)
        if self.phase == "loop_door":
            dx, dy = self.LOOP_DOOR_POS
            tex = get_loop_door_texture()
            arcade.draw_texture_rect(tex, arcade.LBWH(dx - 55, dy - 28, 110, 56))
            r = 62.0 + 4.0 * math.sin(self.pulse_angle * 4.0)
            arcade.draw_circle_outline(dx, dy, r, (96, 236, 245, 190), 2.5)
            ins, tot = self.loop_door_counts
            self.loop_door_label.text = (
                f"PUERTA DEL RETORNO — Ciclo {self.loop_index}/{self.TOTAL_LOOPS} completado · Entrar ({ins}/{tot})"
            )
            self.loop_door_label.draw()

        # 4) Flash blanco-cian al entrar al siguiente bucle
        if self.loop_transition_flash > 0:
            a = int(190 * (self.loop_transition_flash / 0.85))
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (195, 248, 255, a))

        # 5) Barra inferior con progreso de los 7 ciclos + vida de Aión
        if not self.encounter_completed:
            bar_w = 420
            bar_h = 15
            left = SCREEN_WIDTH / 2 - bar_w / 2
            bottom = 14
            accent = tuple(self.boss_info["door_accent"])

            arcade.draw_lbwh_rectangle_filled(left - 6, bottom - 4, bar_w + 12, bar_h + 26, (16, 12, 22, 215))
            arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w, bar_h, arcade.color.DARK_RED)
            if self.phase != "loop_door":
                ratio = max(0.0, self.boss.hp / max(1, self.boss.max_hp))
                bar_col = arcade.color.GOLD if self.phase == "vulnerable" else accent
                arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w * ratio, bar_h, bar_col)
            arcade.draw_lbwh_rectangle_outline(left, bottom, bar_w, bar_h, arcade.color.WHITE, 2)
            self.boss_title_label.text = f"STAGE {self.stage} — AIÓN, EL PÚLSAR DEL RETORNO (CICLO {self.loop_index}/{self.TOTAL_LOOPS})"
            self.boss_title_label.draw()

            if self.phase == "preview":
                self.status_hint_label.text = "¡Observa la secuencia de flechas en la pared norte!"
                self.status_hint_label.color = accent
            elif self.phase == "dance":
                self.status_hint_label.text = (
                    f"Paso {self.step_index + 1}/{len(self.sequence)} — ¡Pisa la flecha correcta antes del pulso ({max(0.0, self.phase_timer):.1f}s)!"
                )
                self.status_hint_label.color = arcade.color.GOLD
            elif self.phase == "vulnerable":
                self.status_hint_label.text = f"¡ESCUDO ROTO! Derrota rápido a Aión (Ciclo {self.loop_index}/{self.TOTAL_LOOPS})"
                self.status_hint_label.color = arcade.color.LIME_GREEN
            else:
                self.status_hint_label.text = f"Cruza la Puerta del Retorno hacia el Ciclo {self.loop_index + 1} / {self.TOTAL_LOOPS}"
                self.status_hint_label.color = accent
            self.status_hint_label.draw()

    def to_net_dict(self) -> dict:
        return {
            "kind": "aion",
            "bid": self.boss_info["boss_id"],
            "title": f"STAGE {self.stage} — AIÓN, EL PÚLSAR DEL RETORNO (CICLO {self.loop_index}/{self.TOTAL_LOOPS})",
            "col": list(self.boss_info["door_accent"]),
            "x": round(self.boss.center_x, 1),
            "y": round(self.boss.center_y, 1),
            "hp": self.boss.hp if self.phase != "loop_door" else 0,
            "mhp": self.boss.max_hp,
            "phase": self.phase,
            "loop": self.loop_index,
            "tloops": self.TOTAL_LOOPS,
            "seq": list(self.sequence),
            "step": self.step_index,
            "pt": round(max(0.0, self.phase_timer), 2),
            "sdur": self.step_duration,
            "pf": round(self.pulse_flash, 2),
            "ltf": round(self.loop_transition_flash, 2),
            "pa": round(self.pulse_angle, 2),
            "ok": bool(self.players_on_target),
            "orb": self.pad_orbit_speed > 0.0,
            "pads": {d: [round(px, 1), round(py, 1)] for d, (px, py) in self.pad_positions.items()},
            "ld": [self.LOOP_DOOR_POS[0], self.LOOP_DOOR_POS[1], self.loop_door_counts[0], self.loop_door_counts[1]],
        }
