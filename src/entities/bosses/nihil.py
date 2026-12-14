import math
import random
import arcade
from PIL import Image, ImageDraw
from src.audio import audio
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, get_stage_boss_info
from src.entities.boss import _notify_shield_block
from src.entities.bosses.base import BaseBossEncounter
from src.graphics.animation import AnimatedSprite

_NIHIL_TEX_CACHE: dict[str, arcade.Texture] = {}


def get_void_orb_texture() -> arcade.Texture:
    """Textura de orbe del vacío (núcleo abismal con halo violeta/magenta)."""
    key = "nihil_void_orb"
    if key in _NIHIL_TEX_CACHE:
        return _NIHIL_TEX_CACHE[key]

    img = Image.new("RGBA", (26, 26), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((1, 1, 25, 25), fill=(155, 58, 225, 130))
    d.ellipse((4, 4, 22, 22), fill=(210, 118, 255, 240))
    d.ellipse((7, 7, 19, 19), fill=(14, 6, 24, 255))
    d.ellipse((15, 8, 19, 12), fill=(245, 220, 255, 235))

    tex = arcade.Texture(name=key, image=img)
    _NIHIL_TEX_CACHE[key] = tex
    return tex


class VoidOrb(arcade.Sprite):
    """Proyectil del vacío disparado por Nihil."""

    def __init__(self, x: float, y: float, target_x: float, target_y: float, speed: float = 4.4, damage: int = 18):
        super().__init__(get_void_orb_texture())
        self.center_x = x
        self.center_y = y
        self.damage = damage
        dx = target_x - x
        dy = target_y - y
        dist = math.hypot(dx, dy) or 1.0
        self.change_x = (dx / dist) * speed
        self.change_y = (dy / dist) * speed

    def update(self, delta_time: float = 1 / 60):
        self.center_x += self.change_x
        self.center_y += self.change_y
        self.angle = (self.angle + 210 * delta_time) % 360


class BlackHoleHazard:
    """Agujero negro móvil que aparece, jala a todos los jugadores hacia su centro (instakill), se mueve y desaparece."""

    CORE_KILL_RADIUS = 33.0
    VISUAL_DISK_RADIUS = 64.0

    def __init__(self, initial_x: float = SCREEN_WIDTH / 2.0, initial_y: float = SCREEN_HEIGHT / 2.0):
        self.state = "spawning"  # "spawning" -> "active" -> "collapsing" -> "absent"
        self.x = initial_x
        self.y = initial_y
        self.move_target = (initial_x, initial_y)

        self.spawn_duration = 1.25
        self.active_duration = 7.4
        self.collapse_duration = 0.65
        self.absent_duration = 1.50

        self.timer = self.spawn_duration
        self.spin_angle = random.uniform(0.0, math.tau)
        self.suction_phase = random.uniform(0.0, 1.0)

    @property
    def progress(self) -> float:
        if self.state == "spawning":
            return 1.0 - max(0.0, self.timer / max(0.01, self.spawn_duration))
        if self.state == "active":
            return max(0.0, self.timer / max(0.01, self.active_duration))
        if self.state == "collapsing":
            return max(0.0, self.timer / max(0.01, self.collapse_duration))
        return 0.0

    def _pick_spawn_position(self, players: arcade.SpriteList, other_holes: list = None) -> tuple[float, float]:
        """Elige una ubicación nueva lejos de los jugadores y separada de otros agujeros negros."""
        alive = [p for p in players if p.is_alive]
        others = [h for h in (other_holes or []) if h is not self and h.state != "absent"]
        best = (SCREEN_WIDTH / 2.0, SCREEN_HEIGHT / 2.0)
        best_score = -1.0
        for _ in range(20):
            cx = random.uniform(155.0, SCREEN_WIDTH - 155.0)
            cy = random.uniform(135.0, SCREEN_HEIGHT - 135.0)
            min_p = min((math.hypot(cx - p.center_x, cy - p.center_y) for p in alive), default=300.0)
            min_h = min((math.hypot(cx - h.x, cy - h.y) for h in others), default=300.0)
            if min_p >= 175.0 and min_h >= 165.0:
                return cx, cy
            score = min(min_p, min_h)
            if score > best_score:
                best_score = score
                best = (cx, cy)
        return best

    def _pick_wander_target(self) -> tuple[float, float]:
        return (
            random.uniform(150.0, SCREEN_WIDTH - 150.0),
            random.uniform(130.0, SCREEN_HEIGHT - 130.0),
        )

    def update(self, delta_time: float, players: arcade.SpriteList, tier: int = 1, other_holes: list = None, vfx=None) -> bool:
        """Actualiza movimiento y estado del agujero negro (la gravedad combinada se aplica en NihilEncounter)."""
        self.spin_angle = (self.spin_angle + delta_time * 3.4) % math.tau
        self.suction_phase = (self.suction_phase + delta_time * 1.9) % 1.0
        self.timer -= delta_time

        if self.state == "spawning":
            if self.timer <= 0:
                self.state = "active"
                self.timer = self.active_duration + (0.6 if tier >= 3 else 0.0)
                self.move_target = self._pick_wander_target()
                audio.play_sfx("special", volume=0.55)
                if vfx:
                    vfx.ring_burst(self.x, self.y, (196, 108, 255), count=18, speed=170, size=13)
                    vfx.add_shake(4.0, 0.18)
            return False

        if self.state == "active":
            dx = self.move_target[0] - self.x
            dy = self.move_target[1] - self.y
            dist = math.hypot(dx, dy)
            move_spd = (106.0 if tier >= 3 else (92.0 if tier == 2 else 78.0)) * delta_time
            if dist < 24.0:
                self.move_target = self._pick_wander_target()
            else:
                self.x += (dx / dist) * move_spd
                self.y += (dy / dist) * move_spd

            if self.timer <= 0:
                self.state = "collapsing"
                self.timer = self.collapse_duration
                if vfx:
                    vfx.ring_burst(self.x, self.y, (145, 70, 220), count=14, speed=145, size=11)
                return True
            return False

        if self.state == "collapsing":
            if self.timer <= 0:
                self.state = "absent"
                self.timer = 1.05 if tier >= 3 else (1.25 if tier == 2 else self.absent_duration)
            return False

        # absent -> reaparece en una ubicación distinta de la sala
        if self.timer <= 0:
            self.x, self.y = self._pick_spawn_position(players, other_holes=other_holes)
            self.state = "spawning"
            self.timer = self.spawn_duration
            if vfx:
                vfx.burst(self.x, self.y, (196, 108, 255), count=10, speed=105, size=9)
        return False

    def draw(self):
        if self.state == "absent":
            return

        if self.state == "spawning":
            p = self.progress
            r = 16.0 + self.VISUAL_DISK_RADIUS * p
            arcade.draw_circle_filled(self.x, self.y, r * 0.55, (28, 10, 44, int(130 * p)))
            arcade.draw_circle_outline(self.x, self.y, r, (196, 108, 255, int(230 * p)), 2.5)
            arcade.draw_circle_outline(self.x, self.y, max(8.0, (1.0 - p) * 110.0), (245, 190, 255, 180), 2.0)
            return

        scale = 1.0 if self.state == "active" else max(0.05, self.progress)
        disk_r = self.VISUAL_DISK_RADIUS * scale
        core_r = self.CORE_KILL_RADIUS * scale

        # Líneas de atracción gravitatoria fluyendo hacia el agujero negro
        if self.state == "active":
            for i in range(10):
                ang = self.spin_angle * 0.6 + (i / 10.0) * math.tau
                t_in = (self.suction_phase + (i % 3) * 0.33) % 1.0
                r_outer = 210.0 * (1.0 - t_in) + core_r + 12.0
                r_inner = max(core_r + 4.0, r_outer - 34.0)
                x1 = self.x + math.cos(ang) * r_outer
                y1 = self.y + math.sin(ang) * r_outer
                x2 = self.x + math.cos(ang) * r_inner
                y2 = self.y + math.sin(ang) * r_inner
                arcade.draw_line(x1, y1, x2, y2, (196, 118, 255, int(130 * (1.0 - t_in * 0.5))), 2.0)

        # Disco de acreción giratorio violeta-magenta
        arcade.draw_circle_filled(self.x, self.y, disk_r, (96, 32, 148, int(82 * scale)))
        arcade.draw_ellipse_outline(
            self.x, self.y, disk_r * 2.1, disk_r * 0.92, (205, 110, 255, int(215 * scale)), 3.0,
            tilt_angle=math.degrees(self.spin_angle * 0.4),
        )
        arcade.draw_ellipse_outline(
            self.x, self.y, disk_r * 1.65, disk_r * 1.15, (245, 195, 255, int(155 * scale)), 2.0,
            tilt_angle=-math.degrees(self.spin_angle * 0.55),
        )
        # Horizonte de sucesos negro absoluto (tocarlo mata)
        arcade.draw_circle_filled(self.x, self.y, core_r, (6, 2, 12, 255))
        arcade.draw_circle_outline(self.x, self.y, core_r + 1.5, (235, 175, 255, int(240 * scale)), 2.5)


class NihilBody(AnimatedSprite):
    """Cuerpo abismal de Nihil con enorme reserva de HP y reacciones elementales."""

    def __init__(self, stage: int, max_hp: int):
        super().__init__(
            sprite_dir="assets/sprites/boss",
            display_size=126,
            hitbox_size=92,
            fallback_color=(196, 108, 255),
        )
        self.stage = stage
        self.boss_info = get_stage_boss_info(stage)
        self.center_x = SCREEN_WIDTH / 2.0
        self.center_y = SCREEN_HEIGHT - 125.0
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


class NihilEncounter(BaseBossEncounter):
    """Stage 5 — Nihil, el Horizonte de Sucesos (3500 HP + 1 -> 2 -> 3 agujeros negros móviles instakill)."""

    def __init__(self, stage: int = 5, num_players: int = 1):
        super().__init__(stage=stage, num_players=num_players)
        coop = self.scaling["coop"]
        # Uno de los jefes con más puntos de vida del juego: combate largo y agotador de desgaste
        max_hp = max(3200, int(round(3500 * coop)))
        self.orb_damage = max(17, int(round(20 * self.scaling["boss_damage_scale"])))
        self.orb_speed = min(5.8, 4.3 + 0.12 * (stage - 1))

        self.boss = NihilBody(stage=stage, max_hp=max_hp)
        self.boss_list = arcade.SpriteList()
        self.boss_list.append(self.boss)
        self.orb_list = arcade.SpriteList()

        # Fases progresivas de agujeros negros: Fase 1 (100-66%): 1 | Fase 2 (66-33%): 2 | Fase 3 (33-0%): 3
        self.black_holes: list[BlackHoleHazard] = [BlackHoleHazard()]
        self.announced_tier = 1
        self.drift_phase = 0.0

        # Patrones alternos de proyectiles: "spread" (abanico), "spiral" (espiral continua), "ring" (anillo)
        self.pattern_cycle = 0
        self.attack_timer = 1.4
        self.spiral_shots_left = 0
        self.spiral_tick = 0.0
        self.spiral_angle = 0.0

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
        self.bh_status_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            56,
            accent,
            10,
            anchor_x="center",
            bold=True,
        )
        self.banner_queue.append((
            "¡EL HORIZONTE DE SUCESOS DESPIERTA! Aléjate siempre del agujero negro y resiste",
            accent,
        ))

    @property
    def hp_tier(self) -> int:
        """1 (100-66%: 1 agujero negro), 2 (66-33%: 2 agujeros negros), 3 (33-0%: 3 agujeros negros)."""
        ratio = self.boss.hp / max(1, self.boss.max_hp)
        if ratio > 2.0 / 3.0:
            return 1
        if ratio > 1.0 / 3.0:
            return 2
        return 3

    @property
    def is_enraged(self) -> bool:
        return self.hp_tier >= 2

    def _sync_black_hole_count(self, players: arcade.SpriteList, vfx=None):
        """Aumenta la cantidad de agujeros negros simultáneos conforme baja la vida de Nihil (1 -> 2 -> 3)."""
        tier = self.hp_tier
        if tier > self.announced_tier:
            self.announced_tier = tier
            if tier == 2:
                self.banner_queue.append((
                    "¡FASE 2/3 (66% HP)! ¡UN SEGUNDO AGUJERO NEGRO SE ABRE EN LA SALA!",
                    (225, 125, 255),
                ))
            elif tier == 3:
                self.banner_queue.append((
                    "¡FASE FINAL 3/3 (33% HP)! ¡3 AGUJEROS NEGROS ACTIVOS — RESISTE AL ABISMO!",
                    arcade.color.RED_ORANGE,
                ))
            if vfx:
                vfx.ring_burst(self.boss.center_x, self.boss.center_y, (196, 108, 255), count=26, speed=210, size=14)
                vfx.add_shake(6.5, 0.3)

        while len(self.black_holes) < tier:
            new_bh = BlackHoleHazard()
            new_bh.x, new_bh.y = new_bh._pick_spawn_position(players, other_holes=self.black_holes)
            new_bh.move_target = new_bh._pick_wander_target()
            self.black_holes.append(new_bh)

    def _apply_combined_gravity(self, delta_time: float, players: arcade.SpriteList, vfx=None):
        """Suma la atracción de todos los agujeros negros activos con tope físico para que siempre sea escapable."""
        active_holes = [bh for bh in self.black_holes if bh.state == "active"]
        if not active_holes:
            return

        tier = self.hp_tier
        # Fuerza base por agujero; cuando hay varios activos se suma vectorialmente pero con tope máximo alcanzable
        per_hole_base = 144.0 if len(active_holes) == 1 else (118.0 if len(active_holes) == 2 else 102.0)
        per_hole_near = 52.0 if len(active_holes) == 1 else 46.0
        max_net_pull = 198.0 if tier == 1 else (212.0 if tier == 2 else 222.0)

        for p in players:
            if not p.is_alive:
                continue

            swallowed = False
            gx, gy = 0.0, 0.0
            for bh in active_holes:
                pdx = bh.x - p.center_x
                pdy = bh.y - p.center_y
                pdist = math.hypot(pdx, pdy)
                if pdist <= bh.CORE_KILL_RADIUS:
                    p.invuln_timer = 0.0
                    p.take_damage(9999, source="instakill")
                    audio.play_sfx("explosion", volume=0.8)
                    if vfx:
                        vfx.ring_burst(bh.x, bh.y, (196, 108, 255), count=28, speed=220, size=15)
                        vfx.spawn_text("¡TRAGADO POR EL ABISMO!", p.center_x, p.top + 18, (220, 125, 255), 14, lifetime=1.4)
                    swallowed = True
                    break
                if pdist > 1e-3:
                    closeness = max(0.0, min(1.0, 1.0 - (pdist / 360.0)))
                    strength = per_hole_base + per_hole_near * closeness
                    gx += (pdx / pdist) * strength
                    gy += (pdy / pdist) * strength

            if swallowed:
                continue

            mag = math.hypot(gx, gy)
            if mag > 1e-3:
                clamped = min(max_net_pull, mag)
                nx = p.center_x + (gx / mag) * clamped * delta_time
                ny = p.center_y + (gy / mag) * clamped * delta_time
                p.center_x = max(66.0, min(SCREEN_WIDTH - 66.0, nx))
                p.center_y = max(66.0, min(SCREEN_HEIGHT - 66.0, ny))

    def _fire_aimed_spread(self, players: arcade.SpriteList, vfx=None):
        alive = [p for p in players if p.is_alive]
        if not alive:
            return
        target = min(alive, key=lambda p: math.hypot(p.center_x - self.boss.center_x, p.center_y - self.boss.center_y))
        bx, by = self.boss.center_x, self.boss.center_y
        self.boss.facing_right = target.center_x >= bx
        self.boss.trigger_attack_animation(0.22)

        base_ang = math.atan2(target.center_y - by, target.center_x - bx)
        angles = (-0.48, -0.24, 0.0, 0.24, 0.48) if not self.is_enraged else (-0.56, -0.34, -0.11, 0.11, 0.34, 0.56)
        for off in angles:
            ang = base_ang + off
            self.orb_list.append(
                VoidOrb(bx, by, bx + math.cos(ang) * 120.0, by + math.sin(ang) * 120.0, speed=self.orb_speed, damage=self.orb_damage)
            )
        if vfx:
            vfx.burst(bx, by, (196, 108, 255), count=7, speed=100, size=9, lifetime=0.22)

    def _fire_void_ring(self, origin_x: float, origin_y: float, count: int = 10, speed_mult: float = 0.82):
        offset = random.uniform(0.0, math.tau)
        for i in range(count):
            ang = offset + (i / count) * math.tau
            self.orb_list.append(
                VoidOrb(
                    origin_x,
                    origin_y,
                    origin_x + math.cos(ang) * 120.0,
                    origin_y + math.sin(ang) * 120.0,
                    speed=self.orb_speed * speed_mult,
                    damage=self.orb_damage,
                )
            )

    def try_damage_boss(self, element: str, base_damage: int, hit_sprite=None, vfx=None) -> tuple[bool, int, bool]:
        died = self.boss.apply_element_hit(element, base_damage)
        dealt = self.boss.last_damage_taken
        if died:
            self.orb_list.clear()
        return died, dealt, False

    def update(self, delta_time: float, players: arcade.SpriteList, wall_list=None, vfx=None, spell_list=None):
        if self.is_defeated:
            return

        if self.boss.update_status(delta_time):
            self.orb_list.clear()
            return

        # 1) Deriva flotante amplia de Nihil en la zona superior-media
        self.drift_phase += delta_time * (0.95 if not self.is_enraged else 1.2)
        tx = SCREEN_WIDTH / 2.0 + math.sin(self.drift_phase) * 265.0
        ty = SCREEN_HEIGHT - 135.0 + math.cos(self.drift_phase * 1.5) * 48.0
        self.boss.change_x = (tx - self.boss.center_x) * min(1.0, delta_time * 2.4)
        self.boss.change_y = (ty - self.boss.center_y) * min(1.0, delta_time * 2.4)
        self.boss.center_x += self.boss.change_x
        self.boss.center_y += self.boss.change_y

        # 2) Sincronizar cantidad de agujeros negros (1 -> 2 -> 3) y aplicar gravedad combinada
        self._sync_black_hole_count(players, vfx=vfx)
        tier = self.hp_tier
        for bh in self.black_holes:
            collapsed = bh.update(delta_time, players, tier=tier, other_holes=self.black_holes, vfx=vfx)
            if collapsed:
                self._fire_void_ring(bh.x, bh.y, count=8 if tier <= 2 else 10, speed_mult=0.72)
        self._apply_combined_gravity(delta_time, players, vfx=vfx)

        # 3) Patrones sostenidos de proyectiles del vacío (abanico -> espiral -> anillo)
        if self.spiral_shots_left > 0:
            self.spiral_tick -= delta_time
            if self.spiral_tick <= 0:
                self.spiral_tick = 0.22 if not self.is_enraged else 0.18
                self.spiral_shots_left -= 1
                self.spiral_angle = (self.spiral_angle + 0.42) % math.tau
                bx, by = self.boss.center_x, self.boss.center_y
                arms = 3 if self.is_enraged else 2
                for k in range(arms):
                    ang = self.spiral_angle + k * (math.tau / arms)
                    self.orb_list.append(
                        VoidOrb(bx, by, bx + math.cos(ang) * 120.0, by + math.sin(ang) * 120.0, speed=self.orb_speed * 0.88, damage=self.orb_damage)
                    )
        else:
            self.attack_timer -= delta_time
            if self.attack_timer <= 0:
                mode = self.pattern_cycle % 3
                self.pattern_cycle += 1
                if mode == 0:
                    self._fire_aimed_spread(players, vfx=vfx)
                    self.attack_timer = 1.55 if not self.is_enraged else 1.25
                elif mode == 1:
                    self.spiral_shots_left = 10 if not self.is_enraged else 13
                    self.spiral_tick = 0.05
                    self.attack_timer = 1.65 if not self.is_enraged else 1.35
                else:
                    self._fire_void_ring(self.boss.center_x, self.boss.center_y, count=12 if self.is_enraged else 10, speed_mult=0.82)
                    audio.play_sfx("special", volume=0.45)
                    self.attack_timer = 1.65 if not self.is_enraged else 1.30

        # Daño de contacto directo con Nihil
        for p in players:
            if p.is_alive and arcade.check_for_collision(p, self.boss):
                dmg = p.take_damage(self.orb_damage, source="boss")
                if dmg > 0:
                    audio.play_sfx("player_hit", volume=0.5)
                    if vfx:
                        vfx.burst(p.center_x, p.center_y, (196, 108, 255), count=8, speed=120)
                        vfx.spawn_text(f"-{dmg}", p.center_x, p.top + 10, arcade.color.RED_ORANGE, 12)
                elif p.was_last_hit_blocked:
                    _notify_shield_block(p, vfx=vfx)

        # Actualizar proyectiles del vacío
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
                    dmg = p.take_damage(orb.damage, source="boss")
                    if dmg > 0:
                        audio.play_sfx("player_hit", volume=0.5)
                        if vfx:
                            vfx.burst(p.center_x, p.center_y, (196, 108, 255), count=8, speed=120)
                            vfx.spawn_text(f"-{dmg}", p.center_x, p.top + 10, arcade.color.RED_ORANGE, 12)
                    elif p.was_last_hit_blocked:
                        _notify_shield_block(p, vfx=vfx)
                    orb.remove_from_sprite_lists()
                    break

    def draw(self):
        any_active = any(bh.state == "active" for bh in self.black_holes)
        any_spawning = any(bh.state == "spawning" for bh in self.black_holes)
        active_count = sum(1 for bh in self.black_holes if bh.state == "active")

        # Atmósfera abismal sutil mientras algún agujero negro jala
        if any_active:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (22, 6, 36, min(70, 32 + 12 * active_count)))

        # 1) Todos los agujeros negros activos (1, 2 o 3 según la fase)
        for bh in self.black_holes:
            bh.draw()

        # 2) Cuerpo de Nihil + aura abismal
        if not self.is_defeated:
            bx, by = self.boss.center_x, self.boss.center_y
            arcade.draw_ellipse_filled(bx, by - 50, 96, 26, (6, 2, 12, 175))
            arcade.draw_circle_outline(bx, by, 68.0 + 3.0 * math.sin(self.drift_phase * 4.0), (196, 108, 255, 185), 2.5)
            self.boss_list.draw()
            self.boss.draw_status_overlay()

        # 3) Proyectiles del vacío
        self.orb_list.draw()

        # 4) Barra de vida enorme de Nihil (3500 HP) con marcas de Fase 1/2/3 + estado de agujeros negros
        if not self.is_defeated:
            bar_w = 460
            bar_h = 16
            left = SCREEN_WIDTH / 2 - bar_w / 2
            bottom = 14
            ratio = max(0.0, self.boss.hp / max(1, self.boss.max_hp))
            accent = tuple(self.boss_info["door_accent"])
            tier = self.hp_tier

            arcade.draw_lbwh_rectangle_filled(left - 6, bottom - 4, bar_w + 12, bar_h + 26, (16, 10, 24, 220))
            arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w, bar_h, (46, 14, 34))
            arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w * ratio, bar_h, accent)
            for frac in (1.0 / 3.0, 2.0 / 3.0):
                mx = left + bar_w * frac
                arcade.draw_line(mx, bottom, mx, bottom + bar_h, (18, 12, 26, 215), 1.8)
            arcade.draw_lbwh_rectangle_outline(left, bottom, bar_w, bar_h, arcade.color.WHITE, 2)
            self.boss_title_label.text = f"STAGE {self.stage} — NIHIL (FASE {tier}/3 · {self.boss.hp}/{self.boss.max_hp})"
            self.boss_title_label.draw()

            if any_active:
                self.bh_status_label.text = (
                    f"FASE {tier}/3 · ¡{active_count} AGUJERO{'S' if active_count > 1 else ''} NEGRO{'S' if active_count > 1 else ''} ACTIVO{'S' if active_count > 1 else ''}! Aléjate del centro"
                )
                self.bh_status_label.color = arcade.color.RED_ORANGE if active_count >= 3 else (235, 145, 255)
            elif any_spawning:
                self.bh_status_label.text = f"FASE {tier}/3 · ¡NUEVO AGUJERO NEGRO ABRIÉNDOSE! Prepárate para alejarte"
                self.bh_status_label.color = arcade.color.YELLOW
            else:
                self.bh_status_label.text = f"FASE {tier}/3 · El abismo se reorganiza... ¡atento a dónde reaparecen!"
                self.bh_status_label.color = arcade.color.LIGHT_GRAY
            self.bh_status_label.draw()

    def to_net_dict(self) -> dict:
        return {
            "kind": "nihil",
            "bid": self.boss_info["boss_id"],
            "title": f"STAGE {self.stage} — NIHIL (FASE {self.hp_tier}/3 · {self.boss.hp}/{self.boss.max_hp})",
            "col": list(self.boss_info["door_accent"]),
            "x": round(self.boss.center_x, 1),
            "y": round(self.boss.center_y, 1),
            "fr": self.boss.facing_right,
            "hp": self.boss.hp,
            "mhp": self.boss.max_hp,
            "bhs": [
                {
                    "st": bh.state,
                    "x": round(bh.x, 1),
                    "y": round(bh.y, 1),
                    "p": round(bh.progress, 2),
                    "ang": round(bh.spin_angle, 2),
                }
                for bh in self.black_holes
            ],
            "orbs": [
                {"x": round(o.center_x, 1), "y": round(o.center_y, 1), "a": round(o.angle, 1)}
                for o in self.orb_list
            ],
        }
