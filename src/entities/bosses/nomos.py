import math
import random
import arcade
from PIL import Image, ImageDraw
from src.audio import audio
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, get_stage_boss_info
from src.entities.boss import _notify_shield_block
from src.entities.bosses.base import BaseBossEncounter
from src.graphics.animation import AnimatedSprite

_NOMOS_TEX_CACHE: dict[str, arcade.Texture] = {}


def get_quasar_bolt_texture() -> arcade.Texture:
    """Textura de lanza/proyectil solar dorado disparado por Nomos."""
    key = "nomos_quasar_bolt"
    if key in _NOMOS_TEX_CACHE:
        return _NOMOS_TEX_CACHE[key]

    img = Image.new("RGBA", (30, 18), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(2, 9), (12, 2), (28, 9), (12, 16)], fill=(255, 200, 56, 225), outline=(255, 245, 195, 255))
    d.polygon([(8, 9), (14, 5), (24, 9), (14, 13)], fill=(255, 255, 240, 255))

    tex = arcade.Texture(name=key, image=img)
    _NOMOS_TEX_CACHE[key] = tex
    return tex


def _point_to_segment_distance(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    vx = x2 - x1
    vy = y2 - y1
    wx = px - x1
    wy = py - y1
    seg_len_sq = vx * vx + vy * vy
    if seg_len_sq <= 1e-6:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, (wx * vx + wy * vy) / seg_len_sq))
    cx = x1 + t * vx
    cy = y1 + t * vy
    return math.hypot(px - cx, py - cy)


def draw_wide_beam_quad(x1: float, y1: float, x2: float, y2: float, half_w: float, color):
    """Dibuja un corredor/rayo grueso con extremos limpios entre (x1, y1) y (x2, y2)."""
    dx = x2 - x1
    dy = y2 - y1
    dist = math.hypot(dx, dy) or 1.0
    nx = -dy / dist * half_w
    ny = dx / dist * half_w
    pts = [
        (x1 + nx, y1 + ny),
        (x2 + nx, y2 + ny),
        (x2 - nx, y2 - ny),
        (x1 - nx, y1 - ny),
    ]
    arcade.draw_polygon_filled(pts, color)


class QuasarBolt(arcade.Sprite):
    """Proyectil solar predictivo (apunta a donde VAS a estar — Demonio de Laplace)."""

    def __init__(self, x: float, y: float, target_x: float, target_y: float, speed: float = 5.8, damage: int = 18):
        super().__init__(get_quasar_bolt_texture())
        self.center_x = x
        self.center_y = y
        self.damage = damage
        dx = target_x - x
        dy = target_y - y
        dist = math.hypot(dx, dy) or 1.0
        self.change_x = (dx / dist) * speed
        self.change_y = (dy / dist) * speed
        self.angle = -math.degrees(math.atan2(dy, dx))

    def update(self, delta_time: float = 1 / 60):
        self.center_x += self.change_x
        self.center_y += self.change_y


class NomosBody(AnimatedSprite):
    """Cuerpo ultra-veloz de Nomos con reacciones elementales."""

    def __init__(self, stage: int, max_hp: int):
        super().__init__(
            sprite_dir="assets/sprites/boss",
            display_size=116,
            hitbox_size=82,
            fallback_color=(255, 224, 96),
        )
        self.stage = stage
        self.boss_info = get_stage_boss_info(stage)
        self.center_x = SCREEN_WIDTH / 2.0
        self.center_y = SCREEN_HEIGHT - 135.0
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


class NomosEncounter(BaseBossEncounter):
    """Stage 4 — Nomos, el Cuásar de Laplace (esquiva predictiva veloz + Rayo Cuásar GIGANTE instakill)."""

    # Puntos desde donde Nomos puede anclarse para disparar su Rayo Cuásar cruzando toda la sala
    RAY_ANCHORS = [
        (135.0, SCREEN_HEIGHT - 115.0),
        (SCREEN_WIDTH - 135.0, SCREEN_HEIGHT - 115.0),
        (135.0, 125.0),
        (SCREEN_WIDTH - 135.0, 125.0),
        (SCREEN_WIDTH / 2.0, SCREEN_HEIGHT - 108.0),
        (125.0, SCREEN_HEIGHT / 2.0),
        (SCREEN_WIDTH - 125.0, SCREEN_HEIGHT / 2.0),
    ]

    # Anclas centrales para Fases 2..4 (3 o 4 rayos radiales cruzando toda la sala)
    MULTI_RAY_ANCHORS = [
        (SCREEN_WIDTH / 2.0, SCREEN_HEIGHT / 2.0),
        (330.0, SCREEN_HEIGHT / 2.0),
        (SCREEN_WIDTH - 330.0, SCREEN_HEIGHT / 2.0),
        (SCREEN_WIDTH / 2.0, 355.0),
        (SCREEN_WIDTH / 2.0, 185.0),
    ]

    RAY_HALF_WIDTH = 66.0  # 132 px de ancho en 1 rayo
    TRIPLE_RAY_HALF_WIDTH = 56.0  # 112 px en 3 rayos
    QUAD_RAY_HALF_WIDTH = 50.0  # 100 px en 4 rayos móviles

    def __init__(self, stage: int = 4, num_players: int = 1):
        super().__init__(stage=stage, num_players=num_players)
        coop = self.scaling["coop"]
        max_hp = max(1800, int(round(2000 * coop)))
        self.bolt_damage = max(16, int(round(19 * self.scaling["boss_damage_scale"])))
        self.bolt_speed = min(7.0, 5.6 + 0.12 * (stage - 1))

        self.boss = NomosBody(stage=stage, max_hp=max_hp)
        self.boss_list = arcade.SpriteList()
        self.boss_list.append(self.boss)
        self.bolt_list = arcade.SpriteList()
        self.last_block_label = "¡ESQUIVADO!"

        # Máquina de estados: "evade" (esquiva ultrarrápida, intocable) -> "aiming" (quieto, muestra línea)
        # -> "firing" (rayo gigante instakill, quieto y vulnerable) -> "recover" (quieto y vulnerable) -> "evade"
        self.phase = "evade"
        self.evade_duration = 5.0
        self.aim_duration = 1.45
        self.aim_lock_time = 0.65  # Los últimos 0.65s fija la línea para que siempre puedas apartarte
        self.fire_duration = 1.65
        self.recover_duration = 1.55
        self.phase_timer = 4.2  # Primer rayo un poco más pronto para presentar la mecánica rápido

        self.move_target = (SCREEN_WIDTH - 180.0, SCREEN_HEIGHT - 140.0)
        self.dodge_cooldown = 0.0
        self.shoot_timer = 1.15
        self.afterimage_timer = 0.0
        self.afterimages: list[dict] = []  # {"x", "y", "fr", "t", "max_t"}

        # Estado del Rayo Cuásar gigante por fases de 25% HP:
        # Fase 1 (100-75%): 1 rayo | Fase 2 (75-50%): 2 rayos | Fase 3 (50-25%): 2 rayos + escudo
        # Fase 4 (25-0%): 4 rayos simultáneos + escudo denso
        self.ray_angle = -math.pi / 2.0
        self.ray_angles: list[float] = [self.ray_angle]
        self.ray_ends: list[tuple[float, float]] = [(SCREEN_WIDTH / 2.0, 40.0)]
        self.active_ray_half_width = self.RAY_HALF_WIDTH
        self.twin_ray_sign = 1.0
        self.ray_locked = False
        self.pulse = 0.0
        self.announced_tier = 1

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
        self.phase_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            56,
            accent,
            10,
            anchor_x="center",
            bold=True,
        )
        self.ray_warn_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 74,
            arcade.color.YELLOW,
            14,
            anchor_x="center",
            bold=True,
        )

    @property
    def is_shielded(self) -> bool:
        return self.phase == "evade"

    @property
    def hp_tier(self) -> int:
        """Fase de Nomos cada 25% de vida: 1 (100-75%), 2 (75-50%), 3 (50-25%), 4 (25-0%)."""
        ratio = self.boss.hp / max(1, self.boss.max_hp)
        if ratio > 0.75:
            return 1
        if ratio > 0.50:
            return 2
        if ratio > 0.25:
            return 3
        return 4

    @property
    def is_enraged(self) -> bool:
        return self.hp_tier >= 3

    @property
    def shield_level(self) -> int:
        """0: sin escudo (Fases 1-2), 1: escudo medio (Fase 3, <=50%), 2: escudo denso (Fase 4, <=25%)."""
        if self.phase not in ("aiming", "firing", "recover"):
            return 0
        tier = self.hp_tier
        if tier == 3:
            return 1
        if tier >= 4:
            return 2
        return 0

    def _current_damage_mult(self) -> float:
        tier = self.hp_tier
        if tier <= 2:
            return 1.0
        if tier == 3:
            # Fase 3 (50%-25%): escudo activo al lanzar rayo reduce daño notablemente
            return 0.52 if self.phase in ("aiming", "firing") else 0.72
        # Fase 4 (25%-0%): escudo mucho más denso, baja mucho más lento la vida
        return 0.30 if self.phase in ("aiming", "firing") else 0.45

    def _spawn_afterimage(self, lifetime: float = 0.28):
        self.afterimages.append({
            "x": self.boss.center_x,
            "y": self.boss.center_y,
            "fr": self.boss.facing_right,
            "t": lifetime,
            "max_t": lifetime,
        })
        if len(self.afterimages) > 10:
            self.afterimages = self.afterimages[-10:]

    def _perform_predictive_dash(self, threat_dx: float, threat_dy: float, vfx=None, show_text: bool = True):
        """Esquiva relámpago perpendicular a la línea de tiro entrante."""
        self._spawn_afterimage(lifetime=0.38)
        ox, oy = self.boss.center_x, self.boss.center_y

        # Vector perpendicular al ataque entrante
        dist = math.hypot(threat_dx, threat_dy)
        if dist < 1e-3:
            ang = random.uniform(0.0, math.tau)
            px, py = math.cos(ang), math.sin(ang)
        else:
            px, py = -threat_dy / dist, threat_dx / dist
            if random.random() < 0.5:
                px, py = -px, -py

        dash_dist = 135.0
        nx = max(110.0, min(SCREEN_WIDTH - 110.0, ox + px * dash_dist))
        ny = max(115.0, min(SCREEN_HEIGHT - 110.0, oy + py * dash_dist))
        # Si quedó pegado al borde, intentar el lado opuesto
        if math.hypot(nx - ox, ny - oy) < 60.0:
            nx = max(110.0, min(SCREEN_WIDTH - 110.0, ox - px * dash_dist))
            ny = max(115.0, min(SCREEN_HEIGHT - 110.0, oy - py * dash_dist))

        self.boss.center_x = nx
        self.boss.center_y = ny
        self.dodge_cooldown = 0.20
        self.move_target = (
            random.uniform(140.0, SCREEN_WIDTH - 140.0),
            random.uniform(135.0, SCREEN_HEIGHT - 125.0),
        )
        audio.play_sfx("special", volume=0.35)
        if vfx:
            vfx.burst(ox, oy, (255, 224, 96), count=8, speed=130, size=9, lifetime=0.22)
            vfx.burst(nx, ny, (255, 245, 190), count=6, speed=95, size=8, lifetime=0.20)
            if show_text:
                vfx.spawn_text("¡PREDICHO!", ox, oy + 22, (255, 224, 96), 11, lifetime=0.65)

    def _update_ray_endpoints(self):
        bx, by = self.boss.center_x, self.boss.center_y
        tier = self.hp_tier
        if tier >= 3:
            # Fases 3 y 4 (<=50% HP): 4 rayos gigantes simultáneos (en cruz/X) que giran lentamente hacia el jugador
            self.active_ray_half_width = self.QUAD_RAY_HALF_WIDTH
            self.ray_angles = [self.ray_angle + i * (math.pi / 2.0) for i in range(4)]
        elif tier == 2:
            # Fase 2 (75%-50% HP): 3 rayos gigantes simultáneos separados a 120°
            self.active_ray_half_width = self.TRIPLE_RAY_HALF_WIDTH
            self.ray_angles = [self.ray_angle + i * (math.tau / 3.0) for i in range(3)]
        else:
            # Fase 1 (100%-75% HP): 1 rayo gigante
            self.active_ray_half_width = self.RAY_HALF_WIDTH
            self.ray_angles = [self.ray_angle]
        self.ray_ends = [
            (bx + math.cos(a) * 1300.0, by + math.sin(a) * 1300.0)
            for a in self.ray_angles
        ]

    def _begin_quasar_aim(self, players: arcade.SpriteList, vfx=None):
        """Nomos se detiene y apunta 1 (F1), 3 (F2) o 4 rayos móviles (F3-F4) simultáneos."""
        self._spawn_afterimage(lifetime=0.4)
        alive = [p for p in players if p.is_alive]
        tier = self.hp_tier
        anchors = self.MULTI_RAY_ANCHORS if tier >= 2 else self.RAY_ANCHORS
        if alive:
            cands = sorted(
                anchors,
                key=lambda pt: min(math.hypot(pt[0] - p.center_x, pt[1] - p.center_y) for p in alive),
                reverse=True,
            )
            ax, ay = random.choice(cands[:3])
        else:
            ax, ay = random.choice(anchors)
        self.boss.center_x = ax
        self.boss.center_y = ay

        self.boss.change_x = 0.0
        self.boss.change_y = 0.0
        self.phase = "aiming"
        self.phase_timer = self.aim_duration + (0.20 if tier >= 3 else 0.0)
        self.ray_locked = False
        self.twin_ray_sign = random.choice((-1.0, 1.0))

        if alive:
            target = random.choice(alive)
            self.ray_angle = math.atan2(target.center_y - self.boss.center_y, target.center_x - self.boss.center_x)
            self.boss.facing_right = target.center_x >= self.boss.center_x
        self._update_ray_endpoints()

        audio.play_sfx("boss_ray", volume=0.55)
        if vfx:
            vfx.ring_burst(self.boss.center_x, self.boss.center_y, (255, 224, 96), count=20, speed=180, size=13)
        if tier >= 4:
            self.banner_queue.append((
                "¡FASE FINAL (<=25%)! 4 RAYOS MÓVILES + ESCUDO DENSO — ¡gira con ellos!",
                arcade.color.RED_ORANGE,
            ))
        elif tier == 3:
            self.banner_queue.append((
                "¡FASE 3 (<=50%)! 4 RAYOS QUE TE PERSIGUEN LENTAMENTE + ESCUDO CUÁSAR",
                arcade.color.ORANGE_RED,
            ))
        elif tier == 2:
            self.banner_queue.append((
                "¡FASE 2 (<=75%)! 3 RAYOS CUÁSAR SIMULTÁNEOS — ¡sal de las 3 líneas!",
                arcade.color.GOLD,
            ))
        else:
            self.banner_queue.append((
                "¡NOMOS SE DETIENE PARA CARGAR EL RAYO CUÁSAR! ¡Apártate de la línea y ATÁCALO!",
                arcade.color.GOLD,
            ))

    def _fire_predictive_bolts(self, players: arcade.SpriteList, vfx=None):
        """Dispara proyectiles adelantándose a la velocidad actual del jugador (Demonio de Laplace)."""
        alive = [p for p in players if p.is_alive]
        if not alive:
            return
        target = min(alive, key=lambda p: math.hypot(p.center_x - self.boss.center_x, p.center_y - self.boss.center_y))
        bx, by = self.boss.center_x, self.boss.center_y
        dist = math.hypot(target.center_x - bx, target.center_y - by)
        lead_frames = min(28.0, dist / max(1.0, self.bolt_speed))
        # Predicción lineal de la posición futura del jugador
        pred_x = target.center_x + target.change_x * lead_frames
        pred_y = target.center_y + target.change_y * lead_frames

        base_ang = math.atan2(pred_y - by, pred_x - bx)
        self.boss.facing_right = pred_x >= bx
        self.boss.trigger_attack_animation(0.20)

        for offset in (-0.22, 0.0, 0.22):
            ang = base_ang + offset
            self.bolt_list.append(
                QuasarBolt(
                    bx,
                    by,
                    bx + math.cos(ang) * 140.0,
                    by + math.sin(ang) * 140.0,
                    speed=self.bolt_speed,
                    damage=self.bolt_damage,
                )
            )
        if vfx:
            vfx.burst(bx, by, (255, 224, 96), count=6, speed=95, size=8, lifetime=0.2)

    def try_damage_boss(self, element: str, base_damage: int, hit_sprite=None, vfx=None) -> tuple[bool, int, bool]:
        # Mientras está en "evade", Nomos predice y esquiva CUALQUIER ataque
        if self.phase == "evade":
            self._perform_predictive_dash(random.uniform(-1, 1), random.uniform(-1, 1), vfx=vfx, show_text=False)
            return False, 0, True

        # Durante "aiming", "firing" y "recover" está quieto y vulnerable (con escudo de reducción desde Fase 3)
        mult = self._current_damage_mult()
        died = self.boss.apply_element_hit(element, base_damage, damage_mult=mult)
        dealt = self.boss.last_damage_taken

        new_tier = self.hp_tier
        if new_tier > self.announced_tier and not died:
            self.announced_tier = new_tier
            if vfx:
                vfx.ring_burst(self.boss.center_x, self.boss.center_y, (255, 210, 80), count=22, speed=200, size=14)
            if new_tier == 2:
                self.banner_queue.append(("¡NOMOS ENTRA EN FASE 2 (75%)! Ahora lanzará 3 rayos simultáneos", arcade.color.GOLD))
            elif new_tier == 3:
                self.banner_queue.append(("¡NOMOS ENTRA EN FASE 3 (50%)! 4 Rayos móviles hacia ti + Escudo", arcade.color.ORANGE_RED))
            elif new_tier == 4:
                self.banner_queue.append(("¡NOMOS ENTRA EN FASE FINAL (25%)! 4 Rayos rápidos + Escudo Denso", arcade.color.RED_ORANGE))

        if died:
            self.bolt_list.clear()
            self.afterimages.clear()
        return died, dealt, False

    def update(self, delta_time: float, players: arcade.SpriteList, wall_list=None, vfx=None, spell_list=None):
        if self.is_defeated:
            return

        self.pulse += delta_time * 8.0
        if self.dodge_cooldown > 0:
            self.dodge_cooldown = max(0.0, self.dodge_cooldown - delta_time)

        # Actualizar estelas/imágenes residuales de velocidad
        for af in list(self.afterimages):
            af["t"] -= delta_time
            if af["t"] <= 0:
                self.afterimages.remove(af)

        if self.boss.update_status(delta_time):
            self.bolt_list.clear()
            self.afterimages.clear()
            return

        self.phase_timer -= delta_time

        if self.phase == "evade":
            # 1) Esquiva proactiva al detectar hechizos de jugadores acercándose en línea recta
            if spell_list is not None and self.dodge_cooldown <= 0:
                bx, by = self.boss.center_x, self.boss.center_y
                for sp in spell_list:
                    dx = bx - sp.center_x
                    dy = by - sp.center_y
                    dist = math.hypot(dx, dy)
                    if dist < 148.0:
                        # Comprobar si el hechizo viene hacia Nomos (o es melee cercano)
                        if getattr(sp, "is_melee", False):
                            self._perform_predictive_dash(dx, dy, vfx=vfx)
                            break
                        dot = sp.change_x * dx + sp.change_y * dy
                        if dot > 0:
                            self._perform_predictive_dash(sp.change_x, sp.change_y, vfx=vfx)
                            break

            # 2) Movimiento sumamente rápido con estelas doradas
            tx, ty = self.move_target
            dx = tx - self.boss.center_x
            dy = ty - self.boss.center_y
            dist = math.hypot(dx, dy)
            speed = (390.0 if self.is_enraged else 330.0) * delta_time
            if dist < 26.0:
                self.move_target = (
                    random.uniform(135.0, SCREEN_WIDTH - 135.0),
                    random.uniform(130.0, SCREEN_HEIGHT - 120.0),
                )
            else:
                self.boss.change_x = (dx / dist) * speed
                self.boss.change_y = (dy / dist) * speed
                self.boss.center_x += self.boss.change_x
                self.boss.center_y += self.boss.change_y

            self.afterimage_timer -= delta_time
            if self.afterimage_timer <= 0:
                self.afterimage_timer = 0.08
                self._spawn_afterimage(lifetime=0.26)

            # 3) Disparos solares predictivos
            self.shoot_timer -= delta_time
            if self.shoot_timer <= 0:
                self.shoot_timer = 1.35 if not self.is_enraged else 1.05
                self._fire_predictive_bolts(players, vfx=vfx)

            if self.phase_timer <= 0:
                self._begin_quasar_aim(players, vfx=vfx)

        elif self.phase == "aiming":
            # Quieto cargando 1 o 2 rayos simultáneos: sigue suavemente al jugador hasta bloquearse los últimos 0.65s
            self.boss.change_x = 0.0
            self.boss.change_y = 0.0
            if self.phase_timer > self.aim_lock_time:
                alive = [p for p in players if p.is_alive]
                if alive:
                    target = min(alive, key=lambda p: math.hypot(p.center_x - self.boss.center_x, p.center_y - self.boss.center_y))
                    desired = math.atan2(target.center_y - self.boss.center_y, target.center_x - self.boss.center_x)
                    diff = (desired - self.ray_angle + math.pi) % math.tau - math.pi
                    self.ray_angle += max(-1.8 * delta_time, min(1.8 * delta_time, diff))
                    self.boss.facing_right = math.cos(self.ray_angle) >= 0
                    self._update_ray_endpoints()
            else:
                self.ray_locked = True

            if self.phase_timer <= 0:
                self.phase = "firing"
                self.phase_timer = self.fire_duration
                audio.play_sfx("explosion", volume=0.82)
                audio.play_sfx("boss_ray", volume=0.8)
                if vfx:
                    vfx.add_shake(10.0, 0.45)
                    vfx.ring_burst(self.boss.center_x, self.boss.center_y, (255, 240, 140), count=28, speed=240, size=16)

        elif self.phase == "firing":
            # Rayos Cuásar GIGANTES activos — INSTAKILL a cualquier jugador que toque alguno!
            self.boss.change_x = 0.0
            self.boss.change_y = 0.0
            bx, by = self.boss.center_x, self.boss.center_y

            # A partir del 50% de vida (Fases 3 y 4): los 4 rayos giran lentamente persiguiendo al jugador
            if self.hp_tier >= 3:
                alive = [p for p in players if p.is_alive]
                if alive and self.ray_angles:
                    target = min(alive, key=lambda p: math.hypot(p.center_x - bx, p.center_y - by))
                    p_ang = math.atan2(target.center_y - by, target.center_x - bx)
                    # Elegir el rayo más cercano angularmente al jugador para girar hacia él
                    diffs = [((p_ang - ra + math.pi) % math.tau - math.pi) for ra in self.ray_angles]
                    closest_diff = min(diffs, key=abs)
                    sweep_speed = 0.56 if self.hp_tier >= 4 else 0.40
                    if abs(closest_diff) > 0.02:
                        step = max(-sweep_speed * delta_time, min(sweep_speed * delta_time, closest_diff))
                        self.ray_angle += step
                        self._update_ray_endpoints()

            for p in players:
                if not p.is_alive:
                    continue
                hit_any_ray = any(
                    _point_to_segment_distance(p.center_x, p.center_y, bx, by, ex, ey) <= (self.active_ray_half_width + 6.0)
                    for ex, ey in self.ray_ends
                )
                if hit_any_ray:
                    p.invuln_timer = 0.0
                    p.take_damage(9999, source="instakill")
                    audio.play_sfx("explosion", volume=0.8)
                    if vfx:
                        vfx.ring_burst(p.center_x, p.center_y, (255, 224, 96), count=24, speed=220, size=15)
                        vfx.spawn_text("¡DESINTEGRADO!", p.center_x, p.top + 16, arcade.color.RED_ORANGE, 14, lifetime=1.4)

            if self.phase_timer <= 0:
                self.phase = "recover"
                self.phase_timer = self.recover_duration
                self.banner_queue.append((
                    "¡Nomos sobrecalentado! Aprovecha para atacarlo antes de que vuelva a esquivar",
                    arcade.color.LIME_GREEN,
                ))

        elif self.phase == "recover":
            self.boss.change_x = 0.0
            self.boss.change_y = 0.0
            if self.phase_timer <= 0:
                self.phase = "evade"
                self.phase_timer = self.evade_duration if not self.is_enraged else 4.2
                self.shoot_timer = 0.85
                self._perform_predictive_dash(1.0, 0.0, vfx=vfx, show_text=False)

        # Actualizar proyectiles solares predictivos
        self.bolt_list.update(delta_time)
        for bolt in list(self.bolt_list):
            out = (
                bolt.center_x < 24 or bolt.center_x > SCREEN_WIDTH - 24
                or bolt.center_y < 24 or bolt.center_y > SCREEN_HEIGHT - 24
            )
            if out or (wall_list is not None and arcade.check_for_collision_with_list(bolt, wall_list)):
                bolt.remove_from_sprite_lists()
                continue
            for p in players:
                if p.is_alive and arcade.check_for_collision(bolt, p):
                    dmg = p.take_damage(bolt.damage, source="boss")
                    if dmg > 0:
                        audio.play_sfx("player_hit", volume=0.5)
                        if vfx:
                            vfx.burst(p.center_x, p.center_y, (255, 224, 96), count=8, speed=120)
                            vfx.spawn_text(f"-{dmg}", p.center_x, p.top + 10, arcade.color.RED_ORANGE, 12)
                    elif p.was_last_hit_blocked:
                        _notify_shield_block(p, vfx=vfx)
                    bolt.remove_from_sprite_lists()
                    break

    def draw(self):
        bx, by = self.boss.center_x, self.boss.center_y

        # 1) Estelas doradas de velocidad
        for af in self.afterimages:
            ratio = max(0.0, af["t"] / max(0.01, af["max_t"]))
            arcade.draw_circle_filled(af["x"], af["y"], 38.0 * ratio + 10.0, (255, 215, 80, int(95 * ratio)))

        # 2) Telegrafiado de 1, 2 o 4 líneas del Rayo Cuásar gigante ("aiming")
        hw = self.active_ray_half_width
        if self.phase == "aiming":
            prog = 1.0 - max(0.0, self.phase_timer / max(0.01, self.aim_duration))
            blink = 0.55 + 0.45 * abs(math.sin(self.pulse * (2.6 if self.ray_locked else 1.2)))
            fill_col = (255, 65, 35, int((50 + 75 * prog) * blink)) if self.ray_locked else (255, 200, 60, int(42 + 48 * prog))
            edge_col = (255, 90, 50, 240) if self.ray_locked else (255, 230, 110, 225)
            for ex, ey in self.ray_ends:
                draw_wide_beam_quad(bx, by, ex, ey, hw, fill_col)
                dx, dy = ex - bx, ey - by
                dist = math.hypot(dx, dy) or 1.0
                nx, ny = -dy / dist * hw, dx / dist * hw
                arcade.draw_line(bx + nx, by + ny, ex + nx, ey + ny, edge_col, 3.0)
                arcade.draw_line(bx - nx, by - ny, ex - nx, ey - ny, edge_col, 3.0)
                arcade.draw_line(bx, by, ex, ey, (255, 255, 220, int(200 * blink)), 2.5)
            arcade.draw_circle_filled(bx, by, 28.0 + 36.0 * prog, (255, 230, 120, int(95 + 110 * prog)))

            ray_count = len(self.ray_ends)
            ray_word = (
                "4 RAYOS MÓVILES"
                if ray_count >= 4
                else ("3 RAYOS CUÁSAR" if ray_count == 3 else "RAYO CUÁSAR")
            )
            self.ray_warn_label.text = (
                f"¡{ray_word} FIJADOS EN {max(0.0, self.phase_timer):.1f}s! ¡SAL DE LAS LÍNEAS!"
                if self.ray_locked
                else f"¡CARGANDO {ray_word} ({max(0.0, self.phase_timer):.1f}s)! Nomos está quieto — ¡ATACA Y ESQUIVA!"
            )
            self.ray_warn_label.color = arcade.color.RED_ORANGE if self.ray_locked else arcade.color.YELLOW
            self.ray_warn_label.draw()

        # 3) RAYOS CUÁSAR GIGANTES ACTIVOS (INSTAKILL)
        elif self.phase == "firing":
            wobble = 5.0 * math.sin(self.pulse * 4.0)
            for ex, ey in self.ray_ends:
                draw_wide_beam_quad(bx, by, ex, ey, hw + 10.0 + wobble, (255, 110, 28, 125))
                draw_wide_beam_quad(bx, by, ex, ey, hw, (255, 210, 65, 225))
                draw_wide_beam_quad(bx, by, ex, ey, hw * 0.52, (255, 255, 240, 250))
            arcade.draw_circle_filled(bx, by, hw + 12.0, (255, 245, 200, 235))
            arcade.draw_circle_outline(bx, by, hw + 22.0 + wobble, (255, 165, 45, 215), 4.0)

        # 4) Cuerpo de Nomos + aura / escudo de fase (Fase 3: escudo medio, Fase 4: escudo denso doble)
        if not self.is_defeated:
            arcade.draw_ellipse_filled(bx, by - 46, 86, 24, (16, 12, 8, 150))
            self.boss_list.draw()
            sh_lvl = self.shield_level
            if self.phase == "evade":
                arcade.draw_circle_outline(bx, by, 62.0 + 4.0 * math.sin(self.pulse), (255, 224, 96, 195), 2.5)
            elif sh_lvl == 1:
                arcade.draw_circle_filled(bx, by, 64.0, (90, 210, 255, 48))
                arcade.draw_circle_outline(bx, by, 64.0 + 2.5 * math.sin(self.pulse), (130, 235, 255, 235), 3.5)
            elif sh_lvl >= 2:
                arcade.draw_circle_filled(bx, by, 68.0, (255, 205, 95, 62))
                arcade.draw_circle_outline(bx, by, 68.0 + 3.0 * math.sin(self.pulse), (255, 245, 185, 250), 4.5)
                arcade.draw_circle_outline(bx, by, 58.0, (120, 235, 255, 225), 3.0)
            else:
                arcade.draw_circle_outline(bx, by, 60.0, (110, 255, 150, 210), 2.5)
            self.boss.draw_status_overlay()

        # 5) Proyectiles solares
        self.bolt_list.draw()

        # 6) Barra inferior de vida + indicador de fase (1..4 cada 25% HP) y escudo
        if not self.is_defeated:
            bar_w = 420
            bar_h = 15
            left = SCREEN_WIDTH / 2 - bar_w / 2
            bottom = 14
            ratio = max(0.0, self.boss.hp / max(1, self.boss.max_hp))
            accent = tuple(self.boss_info["door_accent"])
            tier = self.hp_tier
            sh_lvl = self.shield_level

            arcade.draw_lbwh_rectangle_filled(left - 6, bottom - 4, bar_w + 12, bar_h + 26, (16, 12, 22, 215))
            arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w, bar_h, arcade.color.DARK_RED)
            bar_col = (120, 230, 255) if sh_lvl >= 1 else (arcade.color.LIME_GREEN if self.phase != "evade" else accent)
            arcade.draw_lbwh_rectangle_filled(left, bottom, bar_w * ratio, bar_h, bar_col)
            # Marcas sutiles de 25%, 50%, 75% sobre la barra de vida para leer las fases
            for frac in (0.25, 0.50, 0.75):
                mx = left + bar_w * frac
                arcade.draw_line(mx, bottom, mx, bottom + bar_h, (18, 14, 24, 210), 1.8)
            arcade.draw_lbwh_rectangle_outline(left, bottom, bar_w, bar_h, arcade.color.WHITE, 2)
            self.boss_title_label.text = f"STAGE {self.stage} — NOMOS, EL CUÁSAR DE LAPLACE (FASE {tier}/4)"
            self.boss_title_label.draw()

            if self.phase == "evade":
                self.phase_label.text = f"FASE {tier}/4 · ESQUIVA PREDICTIVA — Rayo Cuásar en {max(0.0, self.phase_timer):.1f}s"
                self.phase_label.color = accent
            elif sh_lvl >= 2:
                self.phase_label.text = "FASE 4/4 · ¡ESCUDO DENSO (Daño -70%)! 4 Rayos persiguiéndote"
                self.phase_label.color = arcade.color.ORANGE_RED
            elif sh_lvl == 1:
                self.phase_label.text = "FASE 3/4 · ¡ESCUDO CUÁSAR (Daño -48%)! 4 Rayos móviles hacia ti"
                self.phase_label.color = arcade.color.CYAN
            elif self.phase == "aiming":
                self.phase_label.text = f"FASE {tier}/4 · ¡NOMOS QUIETO! Apártate de la línea y atácalo"
                self.phase_label.color = arcade.color.YELLOW
            elif self.phase == "firing":
                self.phase_label.text = f"FASE {tier}/4 · ¡RAYO MORTAL ACTIVO! Nomos inmóvil — ¡CASTÍGALO!"
                self.phase_label.color = arcade.color.LIME_GREEN
            else:
                self.phase_label.text = f"FASE {tier}/4 · ¡SOBRECALENTADO! Ventana libre ({max(0.0, self.phase_timer):.1f}s)"
                self.phase_label.color = arcade.color.LIME_GREEN
            self.phase_label.draw()

    def to_net_dict(self) -> dict:
        return {
            "kind": "nomos",
            "bid": self.boss_info["boss_id"],
            "title": f"STAGE {self.stage} — NOMOS, EL CUÁSAR DE LAPLACE (FASE {self.hp_tier}/4)",
            "col": list(self.boss_info["door_accent"]),
            "x": round(self.boss.center_x, 1),
            "y": round(self.boss.center_y, 1),
            "fr": self.boss.facing_right,
            "hp": self.boss.hp,
            "mhp": self.boss.max_hp,
            "phase": self.phase,
            "tier": self.hp_tier,
            "shl": self.shield_level,
            "pt": round(max(0.0, self.phase_timer), 2),
            "adur": self.aim_duration,
            "rl": self.ray_locked,
            "hw": self.active_ray_half_width,
            "rays": [[round(ex, 1), round(ey, 1)] for ex, ey in self.ray_ends],
            "afs": [
                [round(a["x"], 1), round(a["y"], 1), round(max(0.0, a["t"] / max(0.01, a["max_t"])), 2)]
                for a in self.afterimages
            ],
            "bolts": [
                {"x": round(b.center_x, 1), "y": round(b.center_y, 1), "a": round(b.angle, 1)}
                for b in self.bolt_list
            ],
        }
