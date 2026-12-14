import math
import random
import arcade
from PIL import Image, ImageDraw
from src.graphics.animation import AnimatedSprite

_ENEMY_PROJ_TEX_CACHE: dict[tuple[str, int], arcade.Texture] = {}


def _get_mage_orb_texture(size: int = 28, kind: str = "mage") -> arcade.Texture:
    size = max(16, int(size))
    key = (kind, size)
    if key in _ENEMY_PROJ_TEX_CACHE:
        return _ENEMY_PROJ_TEX_CACHE[key]

    if kind == "sniper":
        # Bala energética larga y afilada carmesí-dorada (apuntando +X)
        w = max(30, int(size * 1.6))
        h = max(12, int(size * 0.55))
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        cy = h / 2.0
        d.ellipse((0, cy - h * 0.42, w, cy + h * 0.42), fill=(255, 45, 55, 110))
        d.polygon(
            [(2, cy), (w * 0.65, 2), (w - 1, cy), (w * 0.65, h - 2)],
            fill=(255, 78, 62, 245),
            outline=(255, 235, 165, 255),
        )
        d.line((w * 0.25, cy, w - 3, cy), fill=(255, 255, 235, 255), width=max(2, int(h * 0.22)))
        tex = arcade.Texture(name=f"eproj_sniper_{size}", image=img)
        _ENEMY_PROJ_TEX_CACHE[key] = tex
        return tex

    if kind == "arcane":
        # Orbe rúnico cian-índigo de los Arcanistas
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        c = size / 2.0
        r1 = size * 0.47
        d.ellipse((c - r1, c - r1, c + r1, c + r1), fill=(72, 165, 255, 115))
        pts = [
            (c, c - r1), (c + r1 * 0.72, c - r1 * 0.22),
            (c + r1, c), (c + r1 * 0.72, c + r1 * 0.22),
            (c, c + r1), (c - r1 * 0.72, c + r1 * 0.22),
            (c - r1, c), (c - r1 * 0.72, c - r1 * 0.22),
        ]
        d.polygon(pts, fill=(108, 130, 255, 235), outline=(185, 245, 255, 250))
        r2 = size * 0.20
        d.ellipse((c - r2, c - r2, c + r2, c + r2), fill=(235, 252, 255, 255))
        tex = arcade.Texture(name=f"eproj_arcane_{size}", image=img)
        _ENEMY_PROJ_TEX_CACHE[key] = tex
        return tex

    if kind == "mirror":
        # Fragmento prismático reflejado (magenta-plateado brillante)
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        c = size / 2.0
        r1 = size * 0.46
        d.ellipse((c - r1, c - r1, c + r1, c + r1), fill=(235, 110, 255, 110))
        d.polygon(
            [(c, c - r1), (c + r1 * 0.78, c), (c, c + r1), (c - r1 * 0.78, c)],
            fill=(245, 165, 255, 245),
            outline=(255, 255, 255, 255),
        )
        r2 = size * 0.18
        d.ellipse((c - r2, c - r2, c + r2, c + r2), fill=(255, 255, 255, 255))
        tex = arcade.Texture(name=f"eproj_mirror_{size}", image=img)
        _ENEMY_PROJ_TEX_CACHE[key] = tex
        return tex

    # Orbe clásico de mago (naranja/violeta)
    size = max(24, size)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size / 2.0

    # Aura exterior arcana violeta-carmesí
    r1 = size * 0.47
    d.ellipse((c - r1, c - r1, c + r1, c + r1), fill=(155, 35, 210, 115))

    # Puntas de llama arcana giratorias (estrella de 6 picos)
    pts = []
    for i in range(12):
        ang = (i / 12.0) * math.tau
        rad = size * (0.46 if i % 2 == 0 else 0.28)
        pts.append((c + math.cos(ang) * rad, c + math.sin(ang) * rad))
    d.polygon(pts, fill=(235, 70, 35, 225), outline=(255, 190, 90, 240))

    # Núcleo incandescente
    r2 = size * 0.24
    r3 = size * 0.12
    d.ellipse((c - r2, c - r2, c + r2, c + r2), fill=(255, 145, 45, 255))
    d.ellipse((c - r3, c - r3, c + r3, c + r3), fill=(255, 250, 220, 255))

    tex = arcade.Texture(name=f"mage_orb_{size}", image=img)
    _ENEMY_PROJ_TEX_CACHE[key] = tex
    return tex


class EnemyProjectile(arcade.Sprite):
    """Proyectil disparado por enemigos (mago, francotirador o arcanista)."""
    def __init__(
        self,
        x: float,
        y: float,
        target_x: float,
        target_y: float,
        speed: float = 3.6,
        damage: int = 14,
        size: int = 28,
        kind: str = "mage",
    ):
        super().__init__(_get_mage_orb_texture(size, kind=kind))
        self.center_x = x
        self.center_y = y
        self.damage = damage
        self.orb_size = size
        self.kind = kind
        self.trail_timer = 0.0

        angle = math.atan2(target_y - y, target_x - x)
        self.change_x = math.cos(angle) * speed
        self.change_y = math.sin(angle) * speed
        if kind == "sniper":
            self.angle = -math.degrees(angle)

    def update(self, delta_time: float = 1 / 60):
        self.center_x += self.change_x
        self.center_y += self.change_y
        if self.kind != "sniper":
            self.angle += 280.0 * delta_time
        self.trail_timer += delta_time


class Enemy(AnimatedSprite):
    """Enemigo con arquetipos tácticos (melee, flanker, ranged), pathfinding BFS y estados elementales."""
    def __init__(
        self,
        x: float,
        y: float,
        enemy_type: str = "melee",
        hp_scale: float = 1.0,
        damage_scale: float = 1.0,
        speed_scale: float = 1.0,
        proj_speed_scale: float = 1.0,
        proj_damage: int | None = None,
        proj_size: int = 28,
    ):
        if enemy_type == "melee":
            fallback_color = arcade.color.CRIMSON
        elif enemy_type == "flanker":
            fallback_color = arcade.color.DARK_ORANGE
        else:  # ranged
            fallback_color = arcade.color.PURPLE

        super().__init__(
            sprite_dir=f"assets/sprites/enemies/{enemy_type}",
            display_size=50,
            hitbox_size=24,  # Compacto para rodear pilares sin engancharse
            fallback_color=fallback_color,
        )

        self.center_x = x
        self.center_y = y

        scaled_hp = max(30, int(round(60 * hp_scale)))
        self.hp = scaled_hp
        self.max_hp = scaled_hp
        # Velocidad diferenciada por rol + ligera variación individual para evitar que marchen en fila india
        role_speed_mult = {
            "melee": 1.16,    # DPS agresivo rápido
            "flanker": 1.28,  # DPS ninja muy ágil
            "ranged": 0.98,   # Mago evasivo en diagonal
        }.get(enemy_type, 1.0)
        self._speed_variance = random.uniform(0.93, 1.08)
        self.speed = round(1.8 * speed_scale * role_speed_mult * self._speed_variance, 2)
        self.contact_damage = max(10, int(round(15 * damage_scale)))
        self.proj_damage = proj_damage if proj_damage is not None else max(14, int(round(14 * damage_scale)))
        self.proj_speed = round(3.6 * proj_speed_scale, 2)
        self.proj_size = proj_size
        self.enemy_type = enemy_type
        self.last_damage_taken = 0
        self.last_reaction_triggered = ""
        self.knockback_resistance = 1.0  # 1.0 = normal, <1.0 = pesado/resistente
        self.damage_taken_mult = 1.0     # >1.0 cuando está aturdido (ej. Toro tras chocar muro)
        self.display_size = 50

        # Personalidad de movimiento individual (evita apilamiento al dar vueltas por la sala)
        self._flank_angle = random.uniform(-0.95, 0.95)
        self._flank_retarget_timer = random.uniform(0.8, 1.8)
        self._diag_dir = random.choice(((1, 1), (1, -1), (-1, 1), (-1, -1)))
        self._diag_timer = random.uniform(0.9, 1.7)
        self._cardinal_lock_timer = 0.0
        self._cardinal_axis = "x"

        # Control de ataques a distancia para arquetipos 'ranged' (escala cadencia por nivel)
        self.shoot_cooldown = 0.0
        self.shoot_interval = max(0.95, round(2.1 / max(1.0, speed_scale), 2))

        # Estados y reacciones elementales
        self.status: str | None = None
        self.status_timer = 0.0
        self.burn_tick = 0.0
        self.reaction_text = ""
        self.reaction_timer = 0.0
        self.status_label = arcade.Text("", 0, 0, arcade.color.YELLOW, 9, anchor_x="center", bold=True)

        # Pathfinding / anti-atasco contra pilares
        self._last_pos = (x, y)
        self._stuck_timer = 0.0

        # IA ágil del Ninja ('flanker'): esquive lateral leve + embestida directa para atacar
        self._strafe_sign = random.choice((-1.0, 1.0))
        self._strafe_timer = random.uniform(0.65, 1.35)
        self._dodge_cooldown = 0.0
        self._dodge_timer = 0.0
        self._dodge_vx = 0.0
        self._dodge_vy = 0.0
        self._lunge_cooldown = random.uniform(0.9, 1.6)
        self._lunge_timer = 0.0
        self._lunge_vx = 0.0
        self._lunge_vy = 0.0

    def _show_reaction(self, text: str):
        self.reaction_text = text
        self.reaction_timer = 1.0

    def update_status(self, delta_time: float) -> bool:
        if self.shoot_cooldown > 0:
            self.shoot_cooldown -= delta_time
        if self._dodge_cooldown > 0:
            self._dodge_cooldown = max(0.0, self._dodge_cooldown - delta_time)
        if self._dodge_timer > 0:
            self._dodge_timer = max(0.0, self._dodge_timer - delta_time)
        if self._lunge_cooldown > 0:
            self._lunge_cooldown = max(0.0, self._lunge_cooldown - delta_time)
        if self._lunge_timer > 0:
            self._lunge_timer = max(0.0, self._lunge_timer - delta_time)
        self._strafe_timer -= delta_time
        if self._strafe_timer <= 0:
            self._strafe_sign *= -1.0
            self._strafe_timer = random.uniform(0.65, 1.35)
        self._flank_retarget_timer -= delta_time
        if self._flank_retarget_timer <= 0:
            self._flank_angle = random.uniform(-1.05, 1.05)
            self._flank_retarget_timer = random.uniform(0.9, 1.9)
        self._diag_timer -= delta_time
        if self._diag_timer <= 0:
            self._diag_timer = random.uniform(0.85, 1.65)
            self._diag_dir = random.choice(((1, 1), (1, -1), (-1, 1), (-1, -1)))
        if self._cardinal_lock_timer > 0:
            self._cardinal_lock_timer = max(0.0, self._cardinal_lock_timer - delta_time)
        if self.reaction_timer > 0:
            self.reaction_timer -= delta_time
        if self.status_timer > 0:
            self.status_timer -= delta_time
            if self.status == "quemado":
                self.burn_tick += delta_time
                if self.burn_tick >= 0.5:
                    self.burn_tick = 0.0
                    self.hp = max(0, self.hp - 5)
                    self.trigger_hit_flash(0.1)
                    if self.hp <= 0:
                        return True
            if self.status_timer <= 0:
                self.status = None
                self.burn_tick = 0.0
        self.update_animation(delta_time)
        return self.hp <= 0

    def apply_element_hit(self, element: str, damage: int) -> bool:
        final_damage = damage
        self.last_reaction_triggered = ""

        if self.status == "enredado" and element == "fuego":
            final_damage += 30
            self.status = "quemado"
            self.status_timer = 3.0
            self.burn_tick = 0.0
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
                self.burn_tick = 0.0
            elif element == "oscuridad":
                self.status = "maldito"
                self.status_timer = 3.5

        final_damage = max(1, int(round(final_damage * self.damage_taken_mult)))
        self.last_damage_taken = final_damage
        self.hp = max(0, self.hp - final_damage)
        self.trigger_hit_flash()
        return self.hp <= 0

    def apply_knockback(self, from_x: float, from_y: float, strength: float, wall_list: arcade.SpriteList):
        """Empuje físico suave que respeta los muros de la sala y la resistencia del enemigo."""
        eff_strength = strength * self.knockback_resistance
        if eff_strength <= 0.5:
            return
        dx = self.center_x - from_x
        dy = self.center_y - from_y
        dist = math.hypot(dx, dy)
        if dist < 1e-4:
            return
        nx, ny = dx / dist, dy / dist
        orig_x, orig_y = self.center_x, self.center_y
        self.center_x += nx * eff_strength
        if arcade.check_for_collision_with_list(self, wall_list):
            self.center_x = orig_x
        self.center_y += ny * eff_strength
        if arcade.check_for_collision_with_list(self, wall_list):
            self.center_y = orig_y

    def _pick_diagonal_step(self, dx: float, dy: float, room, evade: bool = True) -> tuple[float, float]:
        """Devuelve un vector unitario en diagonal (45°) para magos/distancia que evitan al jugador."""
        diag_unit = 0.70710678
        candidates = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
        scored: list[tuple[float, float, float]] = []
        dist = max(1e-4, math.hypot(dx, dy))
        to_px, to_py = dx / dist, dy / dist

        for sx, sy in candidates:
            vx, vy = sx * diag_unit, sy * diag_unit
            # Comprobar que la diagonal no nos estampe inmediatamente contra un muro/pilar
            if room is not None:
                c1 = room._to_cell(self.center_x + vx * 34, self.center_y + vy * 34)
                c2 = room._to_cell(self.center_x + vx * 56, self.center_y + vy * 56)
                if c1 in room.blocked_cells or c2 in room.blocked_cells:
                    continue
            dot = vx * to_px + vy * to_py
            # evade=True prefiere alejarse (dot negativo); evade=False prefiere orbitar/acercarse en diagonal
            score = (-dot if evade else dot)
            # Pequeño sesgo a mantener su diagonal actual para que el movimiento se vea limpio y no tiemble
            if (sx, sy) == self._diag_dir:
                score += 0.35
            scored.append((score, vx, vy))

        if not scored:
            return self._diag_dir[0] * diag_unit, self._diag_dir[1] * diag_unit
        scored.sort(key=lambda t: t[0], reverse=True)
        _, best_x, best_y = scored[0]
        self._diag_dir = (1 if best_x > 0 else -1, 1 if best_y > 0 else -1)
        return best_x, best_y

    def _pick_straight_line_step(self, dx: float, dy: float, effective_speed: float) -> tuple[float, float]:
        """Movimiento en líneas rectas marcadas para enemigos Tanque (ejes rectos con inercia)."""
        if self._cardinal_lock_timer <= 0:
            if abs(dx) >= abs(dy) * 1.15:
                self._cardinal_axis = "x"
            elif abs(dy) >= abs(dx) * 1.15:
                self._cardinal_axis = "y"
            else:
                self._cardinal_axis = "x" if abs(dx) >= abs(dy) else "y"
            self._cardinal_lock_timer = 0.55

        if self._cardinal_axis == "x" and abs(dx) > 18.0:
            return (1.0 if dx > 0 else -1.0) * effective_speed, 0.0
        if self._cardinal_axis == "y" and abs(dy) > 18.0:
            return 0.0, (1.0 if dy > 0 else -1.0) * effective_speed
        dist = max(1e-4, math.hypot(dx, dy))
        return (dx / dist) * effective_speed, (dy / dist) * effective_speed

    def apply_separation(self, all_enemies, min_dist: float = 58.0, strength: float = 0.72):
        """Fuerza suave anti-apilamiento: impide que los enemigos se fusionen en una sola bola."""
        if not all_enemies or (abs(self.change_x) < 1e-3 and abs(self.change_y) < 1e-3):
            return
        sep_x, sep_y = 0.0, 0.0
        count = 0
        for other in all_enemies:
            if other is self:
                continue
            ox = self.center_x - other.center_x
            oy = self.center_y - other.center_y
            d = math.hypot(ox, oy)
            if 0.001 < d < min_dist:
                weight = (min_dist - d) / min_dist
                sep_x += (ox / d) * weight
                sep_y += (oy / d) * weight
                count += 1
        if count > 0:
            spd = math.hypot(self.change_x, self.change_y)
            nx = self.change_x + sep_x * spd * strength
            ny = self.change_y + sep_y * spd * strength
            nlen = math.hypot(nx, ny)
            if nlen > 1e-4:
                # Preservar la velocidad propia de cada arquetipo
                self.change_x = (nx / nlen) * spd
                self.change_y = (ny / nlen) * spd

    def chase_or_tactics(
        self,
        target_x: float,
        target_y: float,
        wall_list: arcade.SpriteList,
        enemy_projectiles: arcade.SpriteList = None,
        room=None,
        spell_list=None,
        delta_time: float = 1 / 60,
        players=None,
        vfx=None,
        damage_callback=None,
        all_enemies=None,
    ):
        dx = target_x - self.center_x
        dy = target_y - self.center_y
        dist = math.hypot(dx, dy)

        if dist == 0:
            self.change_x = 0
            self.change_y = 0
            return

        effective_speed = self.speed * (0.55 if self.status == "enredado" else 1.0)

        # Detectar si quedó frenado contra una estructura
        moved = math.hypot(self.center_x - self._last_pos[0], self.center_y - self._last_pos[1])
        self._last_pos = (self.center_x, self.center_y)
        if (abs(self.change_x) > 0.1 or abs(self.change_y) > 0.1) and moved < 0.25:
            self._stuck_timer += 1 / 60
        else:
            self._stuck_timer = max(0.0, self._stuck_timer - 1 / 30)

        has_los = True if room is None else room.has_line_of_sight(self.center_x, self.center_y, target_x, target_y)

        # Si hay un pilar en medio (o se atascó), usar pathfinding BFS para rodearlo suavemente
        if room is not None and (not has_los or self._stuck_timer > 0.18):
            waypoint = room.get_next_path_target(self.center_x, self.center_y, target_x, target_y)
            if waypoint is not None:
                wdx = waypoint[0] - self.center_x
                wdy = waypoint[1] - self.center_y
                wdist = math.hypot(wdx, wdy)
                if wdist > 1e-3:
                    self.change_x = (wdx / wdist) * effective_speed
                    self.change_y = (wdy / wdist) * effective_speed
                    return

        dir_x = dx / dist
        dir_y = dy / dist

        if self.enemy_type == "melee":
            # DPS agresivo y veloz: se mueve libremente rodeando desde ángulos distintos (no en fila india)
            if dist > 85.0:
                base_ang = math.atan2(dy, dx)
                # Reduce el ángulo de rodeo conforme se acerca para cerrar el golpe
                angle_scale = min(1.0, (dist - 85.0) / 180.0)
                move_ang = base_ang + self._flank_angle * angle_scale
                self.change_x = math.cos(move_ang) * effective_speed
                self.change_y = math.sin(move_ang) * effective_speed
            else:
                self.change_x = dir_x * effective_speed * 1.08
                self.change_y = dir_y * effective_speed * 1.08
            self.apply_separation(all_enemies, min_dist=56.0, strength=0.80)

        elif self.enemy_type == "flanker":
            # 1) Si ya está ejecutando un esquive leve o una embestida directa, mantener su impulso
            if self._dodge_timer > 0:
                self.change_x = self._dodge_vx
                self.change_y = self._dodge_vy
                return
            if self._lunge_timer > 0:
                self.change_x = self._lunge_vx
                self.change_y = self._lunge_vy
                return

            # 2) Esquive lateral leve ante proyectiles entrantes (sin alejarse del jugador)
            if spell_list is not None and self._dodge_cooldown <= 0:
                for sp in spell_list:
                    if getattr(sp, "is_melee", False):
                        continue
                    svx = getattr(sp, "change_x", 0.0)
                    svy = getattr(sp, "change_y", 0.0)
                    sspd = math.hypot(svx, svy)
                    if sspd < 0.5:
                        continue
                    to_ex = self.center_x - sp.center_x
                    to_ey = self.center_y - sp.center_y
                    sdist = math.hypot(to_ex, to_ey)
                    if 16.0 < sdist < 125.0:
                        dot = (to_ex * svx + to_ey * svy) / (sdist * sspd)
                        if dot > 0.72:
                            # Paso lateral perpendicular al proyectil + ligero avance hacia el jugador
                            px = -svy / sspd
                            py = svx / sspd
                            side = 1.0 if (to_ex * px + to_ey * py) >= 0 else -1.0
                            mx = px * side * 0.85 + dir_x * 0.35
                            my = py * side * 0.85 + dir_y * 0.35
                            mlen = max(1e-4, math.hypot(mx, my))
                            self._dodge_vx = (mx / mlen) * effective_speed * 2.05
                            self._dodge_vy = (my / mlen) * effective_speed * 2.05
                            self._dodge_timer = 0.19
                            self._dodge_cooldown = 1.65
                            self.change_x = self._dodge_vx
                            self.change_y = self._dodge_vy
                            return

            # 3) A corta distancia: embestida directa para alcanzar y golpear al jugador
            if dist < 150.0 and self._lunge_cooldown <= 0:
                self._lunge_vx = dir_x * effective_speed * 1.95
                self._lunge_vy = dir_y * effective_speed * 1.95
                self._lunge_timer = 0.38
                self._lunge_cooldown = 1.35
                self.facing_right = dir_x >= 0
                self.trigger_attack_animation(0.28)
                self.change_x = self._lunge_vx
                self.change_y = self._lunge_vy
                return

            # 4) Aproximación constante en espiral cerrada (siempre reduce distancia hacia el jugador!)
            tangent_x = -dir_y * self._strafe_sign
            tangent_y = dir_x * self._strafe_sign
            if dist < 68.0:
                # Muy cerca: ir directo al contacto sin rodeos
                self.change_x = dir_x * effective_speed * 1.25
                self.change_y = dir_y * effective_speed * 1.25
            else:
                fwd_w = 0.80 if dist < 140.0 else 0.86
                str_w = 0.52 if dist < 140.0 else 0.44
                mx = dir_x * fwd_w + tangent_x * str_w
                my = dir_y * fwd_w + tangent_y * str_w
                mlen = max(1e-4, math.hypot(mx, my))
                self.change_x = (mx / mlen) * effective_speed * 1.15
                self.change_y = (my / mlen) * effective_speed * 1.15
            self.apply_separation(all_enemies, min_dist=54.0, strength=0.82)

        elif self.enemy_type == "ranged":
            # Mago: se mueve en diagonales tratando de evitarte y disparando desde ángulos abiertos
            if dist < 195.0:
                vx, vy = self._pick_diagonal_step(dx, dy, room, evade=True)
                self.change_x = vx * effective_speed * 1.08
                self.change_y = vy * effective_speed * 1.08
            elif dist > 330.0:
                vx, vy = self._pick_diagonal_step(dx, dy, room, evade=False)
                self.change_x = vx * effective_speed * 0.96
                self.change_y = vy * effective_speed * 0.96
            else:
                # A distancia óptima: deslizarse suavemente en diagonal mientras dispara (no estático en bola)
                vx, vy = self._pick_diagonal_step(dx, dy, room, evade=True)
                self.change_x = vx * effective_speed * 0.55
                self.change_y = vy * effective_speed * 0.55
                if self.shoot_cooldown <= 0 and enemy_projectiles is not None and has_los:
                    enemy_projectiles.append(
                        EnemyProjectile(
                            self.center_x,
                            self.center_y,
                            target_x,
                            target_y,
                            speed=self.proj_speed,
                            damage=self.proj_damage,
                            size=self.proj_size,
                        )
                    )
                    self.shoot_cooldown = self.shoot_interval
                    self.facing_right = target_x >= self.center_x
                    self.trigger_attack_animation(0.22)
            self.apply_separation(all_enemies, min_dist=68.0, strength=0.90)

    def draw_telegraph(self):
        """Hook sobrescrito por arquetipos avanzados (láser, tajo pesado, carril de embestida, aturdimiento)."""
        return

    def to_net_extra(self) -> dict | None:
        """Datos ligeros de telégrafo/estado para sincronización OnlineClientView."""
        return None

    def draw_hp_bar(self):
        bar_width = 34
        bar_height = 5
        cx = self.center_x
        cy = self.top + 6

        arcade.draw_lbwh_rectangle_filled(
            cx - bar_width / 2,
            cy - bar_height / 2,
            bar_width,
            bar_height,
            arcade.color.DARK_GRAY,
        )

        filled = (self.hp / self.max_hp) * bar_width
        if filled > 0:
            arcade.draw_lbwh_rectangle_filled(
                cx - bar_width / 2,
                cy - bar_height / 2,
                filled,
                bar_height,
                arcade.color.RED,
            )

        status_text = self.reaction_text if self.reaction_timer > 0 else (f"[{self.status.upper()}]" if self.status else "")
        if status_text:
            self.status_label.text = status_text
            self.status_label.x = cx
            self.status_label.y = cy + 9
            self.status_label.color = arcade.color.GOLD if self.reaction_timer > 0 else arcade.color.LIGHT_GRAY
            self.status_label.draw()
