import math
import random
import arcade
from PIL import Image, ImageDraw
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, TILE_SIZE
from src.entities.enemy import Enemy, EnemyProjectile

CUSTOM_ENEMY_TYPES = {"sniper", "juggernaut", "charger", "arcanist", "kamikaze", "slime"}

_CUSTOM_ENEMY_TEX_CACHE: dict[str, arcade.Texture] = {}


def get_custom_enemy_texture(enemy_type: str) -> arcade.Texture:
    """Texturas procedurales distintivas de alta legibilidad para los nuevos arquetipos."""
    if enemy_type in _CUSTOM_ENEMY_TEX_CACHE:
        return _CUSTOM_ENEMY_TEX_CACHE[enemy_type]

    if enemy_type == "sniper":
        # Francotirador Astral: capa verde bosque, visor carmesí y rifle largo dorado
        img = Image.new("RGBA", (60, 60), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((14, 46, 44, 56), fill=(10, 12, 16, 130))
        # Capa larga asimétrica
        d.polygon([(14, 48), (18, 22), (38, 22), (42, 48), (28, 44)], fill=(26, 74, 58, 255), outline=(14, 34, 28, 255))
        d.polygon([(19, 44), (22, 26), (34, 26), (37, 44)], fill=(42, 112, 86, 255))
        # Capucha y visor brillante
        d.ellipse((19, 8, 39, 26), fill=(22, 58, 46, 255), outline=(12, 28, 22, 255))
        d.rectangle((23, 14, 37, 22), fill=(16, 20, 26, 255))
        d.ellipse((28, 15, 36, 21), fill=(255, 68, 72, 255), outline=(255, 225, 165, 255))
        # Rifle largo astral apuntando a la derecha
        d.rectangle((24, 28, 58, 33), fill=(52, 56, 68, 255), outline=(22, 24, 30, 255))
        d.rectangle((34, 25, 45, 28), fill=(235, 185, 72, 255))
        d.ellipse((53, 27, 59, 34), fill=(255, 95, 75, 255), outline=(255, 245, 210, 255))
        tex = arcade.Texture(name="enemy_sniper_tex", image=img)

    elif enemy_type == "juggernaut":
        # Tanque de Espada Pesada: armadura colosal de placas acero-carmesí + espadón gigante
        img = Image.new("RGBA", (72, 72), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((10, 56, 56, 68), fill=(10, 8, 14, 150))
        # Piernas acorazadas
        d.rounded_rectangle((17, 45, 29, 62), radius=3, fill=(68, 74, 88, 255), outline=(24, 26, 34, 255), width=2)
        d.rounded_rectangle((35, 45, 47, 62), radius=3, fill=(68, 74, 88, 255), outline=(24, 26, 34, 255), width=2)
        # Coraza masiva + tabardo carmesí
        d.rounded_rectangle((12, 20, 52, 50), radius=7, fill=(92, 98, 116, 255), outline=(24, 26, 36, 255), width=2)
        d.rectangle((26, 24, 38, 49), fill=(175, 34, 46, 255), outline=(235, 190, 95, 255))
        # Hombreras con púas
        d.ellipse((6, 18, 24, 34), fill=(138, 42, 52, 255), outline=(235, 195, 105, 255), width=2)
        d.ellipse((40, 18, 58, 34), fill=(138, 42, 52, 255), outline=(235, 195, 105, 255), width=2)
        # Yelmo con visera ardiente
        d.rounded_rectangle((20, 6, 44, 24), radius=5, fill=(108, 116, 134, 255), outline=(24, 26, 36, 255), width=2)
        d.rectangle((24, 13, 40, 17), fill=(255, 92, 54, 255))
        # Espadón colosal diagonal
        d.polygon([(50, 48), (64, 8), (69, 12), (56, 50)], fill=(215, 224, 238, 255), outline=(52, 58, 74, 255))
        d.line((53, 47, 65, 12), fill=(255, 255, 255, 230), width=2)
        d.rectangle((45, 44, 60, 49), fill=(228, 175, 65, 255), outline=(52, 34, 16, 255))
        tex = arcade.Texture(name="enemy_juggernaut_tex", image=img)

    elif enemy_type == "charger":
        # Toro / Minotauro de Embestida: torso musculoso marrón-cobre, cuernos curvos y anillo nasal dorado
        img = Image.new("RGBA", (66, 66), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((10, 50, 56, 62), fill=(14, 10, 8, 145))
        # Torso fornido con peto de hierro
        d.rounded_rectangle((14, 22, 52, 52), radius=9, fill=(118, 62, 38, 255), outline=(44, 22, 14, 255), width=2)
        d.polygon([(20, 26), (46, 26), (42, 42), (24, 42)], fill=(72, 68, 76, 255), outline=(215, 165, 78, 255))
        # Cabeza de toro
        d.ellipse((18, 10, 48, 34), fill=(96, 48, 28, 255), outline=(38, 18, 10, 255), width=2)
        # Cuernos curvos marfil prominentes
        d.polygon([(20, 18), (6, 8), (11, 4), (24, 12)], fill=(242, 232, 206, 255), outline=(92, 76, 56, 255))
        d.polygon([(46, 18), (60, 8), (55, 4), (42, 12)], fill=(242, 232, 206, 255), outline=(92, 76, 56, 255))
        # Ojos encendidos + hocico + anillo nasal dorado
        d.ellipse((24, 17, 29, 22), fill=(255, 110, 40, 255))
        d.ellipse((37, 17, 42, 22), fill=(255, 110, 40, 255))
        d.ellipse((25, 24, 41, 33), fill=(142, 82, 56, 255))
        d.arc((28, 28, 38, 38), start=0, end=200, fill=(255, 212, 72, 255), width=2)
        # Pezuñas
        d.rectangle((18, 48, 28, 57), fill=(36, 28, 26, 255))
        d.rectangle((38, 48, 48, 57), fill=(36, 28, 26, 255))
        tex = arcade.Texture(name="enemy_charger_tex", image=img)

    elif enemy_type == "arcanist":
        # Arcanista de Ráfagas: túnica azul índigo con corona rúnica y cristal levitante
        img = Image.new("RGBA", (60, 60), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((14, 46, 46, 56), fill=(30, 60, 130, 110))
        # Túnica flotante índigo-violeta
        d.polygon([(14, 50), (20, 22), (40, 22), (46, 50), (30, 46)], fill=(48, 42, 128, 255), outline=(140, 200, 255, 240))
        d.polygon([(23, 47), (26, 25), (34, 25), (37, 47)], fill=(96, 138, 255, 235))
        # Cabeza con ojos cian y corona rúnica
        d.ellipse((21, 10, 39, 26), fill=(32, 26, 82, 255), outline=(150, 220, 255, 255), width=2)
        d.ellipse((25, 16, 29, 20), fill=(155, 248, 255, 255))
        d.ellipse((32, 16, 36, 20), fill=(155, 248, 255, 255))
        d.polygon([(22, 11), (26, 3), (30, 9), (34, 3), (38, 11)], fill=(235, 205, 110, 255))
        # Báculo cristalino brillante
        d.line((46, 50, 46, 14), fill=(165, 130, 82, 255), width=3)
        d.polygon([(46, 5), (52, 13), (46, 21), (40, 13)], fill=(125, 235, 255, 255), outline=(245, 252, 255, 255))
        tex = arcade.Texture(name="enemy_arcanist_tex", image=img)

    elif enemy_type == "kamikaze":
        # Kamikaze Explosivo: criatura veloz en llamas con bomba/núcleo ardiente y mecha chispeante
        img = Image.new("RGBA", (54, 54), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((12, 42, 42, 51), fill=(25, 8, 6, 140))
        # Aura ardiente exterior
        d.ellipse((7, 13, 47, 47), fill=(255, 72, 24, 95))
        # Cuerpo-bomba oscuro con grietas incandescentes
        d.ellipse((11, 16, 43, 46), fill=(46, 20, 26, 255), outline=(255, 118, 42, 255), width=2)
        d.ellipse((17, 23, 37, 41), fill=(235, 58, 28, 235))
        d.ellipse((22, 28, 32, 37), fill=(255, 224, 92, 255))
        # Ojos frenéticos amarillos
        d.polygon([(17, 24), (25, 27), (19, 30)], fill=(255, 248, 175, 255))
        d.polygon([(37, 24), (29, 27), (35, 30)], fill=(255, 248, 175, 255))
        # Mecha encendida + chispa arriba
        d.line((27, 16, 31, 8), fill=(185, 148, 95, 255), width=3)
        d.ellipse((27, 2, 37, 12), fill=(255, 220, 65, 255), outline=(255, 95, 35, 255))
        d.ellipse((30, 5, 34, 9), fill=(255, 255, 240, 255))
        tex = arcade.Texture(name="enemy_kamikaze_tex", image=img)

    elif enemy_type == "slime":
        # Slime Gelatinoso Verde-Esmeralda: cuerpo translúcido elástico, burbujas internas y ojos vivaces
        img = Image.new("RGBA", (72, 72), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((8, 52, 64, 66), fill=(12, 36, 18, 135))
        # Cúpula gelatinosa principal
        d.ellipse((6, 14, 66, 62), fill=(42, 205, 96, 225), outline=(145, 255, 175, 255), width=3)
        d.ellipse((12, 20, 60, 56), fill=(68, 232, 118, 205))
        # Brillos líquidos superiores y burbujas internas
        d.ellipse((16, 20, 32, 30), fill=(195, 255, 212, 215))
        d.ellipse((46, 42, 55, 51), fill=(26, 148, 66, 195))
        d.ellipse((18, 44, 25, 51), fill=(26, 148, 66, 185))
        # Ojos expresivos y sonrisa traviesa
        d.ellipse((22, 31, 32, 42), fill=(18, 34, 22, 255))
        d.ellipse((40, 31, 50, 42), fill=(18, 34, 22, 255))
        d.ellipse((24, 33, 28, 37), fill=(255, 255, 255, 255))
        d.ellipse((42, 33, 46, 37), fill=(255, 255, 255, 255))
        d.arc((29, 39, 43, 49), start=10, end=170, fill=(18, 52, 26, 255), width=2)
        tex = arcade.Texture(name="enemy_slime_tex", image=img)

    _CUSTOM_ENEMY_TEX_CACHE[enemy_type] = tex
    return tex


def _apply_custom_texture(enemy: Enemy, enemy_type: str, display_size: int, hitbox_size: int):
    tex_r = get_custom_enemy_texture(enemy_type)
    tex_l = tex_r.flip_left_right()
    enemy._anims_right = {"idle": [tex_r], "walk": [tex_r], "attack": [tex_r]}
    enemy._anims_left = {"idle": [tex_l], "walk": [tex_l], "attack": [tex_l]}
    enemy.texture = tex_r
    enemy.display_size = display_size
    enemy._display_size = display_size
    enemy._hitbox_size = hitbox_size
    enemy._base_scale = display_size / max(1, tex_r.width)
    enemy.scale = enemy._base_scale
    enemy._apply_consistent_hitbox()


def _raycast_to_wall(x: float, y: float, dx: float, dy: float, room, max_dist: float = 900.0) -> tuple[float, float]:
    max_w = getattr(room, "pixel_width", SCREEN_WIDTH) if room is not None else SCREEN_WIDTH
    max_h = getattr(room, "pixel_height", SCREEN_HEIGHT) if room is not None else SCREEN_HEIGHT
    step = 16.0
    ex, ey = x, y
    traveled = 0.0
    while traveled < max_dist:
        traveled += step
        nx = x + dx * traveled
        ny = y + dy * traveled
        if nx < 24 or nx > max_w - 24 or ny < 24 or ny > max_h - 24:
            return nx, ny
        if room is not None and room._to_cell(nx, ny) in room.blocked_cells:
            return nx, ny
        ex, ey = nx, ny
    return ex, ey


class SniperEnemy(Enemy):
    """Francotirador Astral: mantiene distancia, proyecta mira láser roja y dispara balas de alta velocidad."""

    def __init__(self, x: float, y: float, **kwargs):
        kwargs["enemy_type"] = "sniper"
        super().__init__(x, y, **kwargs)
        _apply_custom_texture(self, "sniper", display_size=52, hitbox_size=24)

        self.hp = max(28, int(round(self.hp * 0.85)))
        self.max_hp = self.hp
        self.speed = round(self.speed * 0.94, 2)
        self.proj_damage = max(18, int(round(self.proj_damage * 1.45)))
        self.proj_speed = min(13.5, round(max(8.2, self.proj_speed * 2.35), 2))

        self.aim_duration = 1.05
        self.lock_window = 0.28
        self.reload_interval = max(1.25, 2.35 / max(1.0, kwargs.get("speed_scale", 1.0) * 0.85))
        self.state = "reposition"  # reposition | aiming
        self.state_timer = random.uniform(0.45, 1.0)
        self.aim_angle = 0.0
        self.laser_end = (x, y)

    def update_status(self, delta_time: float) -> bool:
        if self.state_timer > 0:
            self.state_timer = max(0.0, self.state_timer - delta_time)
        return super().update_status(delta_time)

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
        if dist < 1e-4:
            self.change_x = self.change_y = 0
            return

        effective_speed = self.speed * (0.55 if self.status == "enredado" else 1.0)
        has_los = True if room is None else room.has_line_of_sight(self.center_x, self.center_y, target_x, target_y)

        if self.state == "aiming":
            self.change_x = 0
            self.change_y = 0
            # Seguir suavemente al jugador hasta el tramo final de bloqueo (para permitir esquive justo)
            if self.state_timer > self.lock_window:
                desired = math.atan2(dy, dx)
                diff = (desired - self.aim_angle + math.pi) % math.tau - math.pi
                self.aim_angle += diff * min(1.0, delta_time * 7.0)
            adx, ady = math.cos(self.aim_angle), math.sin(self.aim_angle)
            self.facing_right = adx >= 0
            self.laser_end = _raycast_to_wall(self.center_x, self.center_y, adx, ady, room, max_dist=960.0)

            if self.state_timer <= 0:
                if enemy_projectiles is not None:
                    enemy_projectiles.append(
                        EnemyProjectile(
                            self.center_x + adx * 18,
                            self.center_y + ady * 18,
                            self.center_x + adx * 200,
                            self.center_y + ady * 200,
                            speed=self.proj_speed,
                            damage=self.proj_damage,
                            size=22,
                            kind="sniper",
                        )
                    )
                    self.trigger_attack_animation(0.22)
                    if vfx:
                        vfx.burst(self.center_x + adx * 20, self.center_y + ady * 20, (255, 110, 80), count=6, speed=110, size=7, lifetime=0.18)
                self.state = "reposition"
                self.state_timer = self.reload_interval
            return

        # Modo reposicionamiento: buscar línea de visión a larga distancia (280..480px)
        if room is not None and not has_los:
            wp = room.get_next_path_target(self.center_x, self.center_y, target_x, target_y)
            if wp is not None:
                wdx, wdy = wp[0] - self.center_x, wp[1] - self.center_y
                wdist = math.hypot(wdx, wdy)
                if wdist > 1e-3:
                    self.change_x = (wdx / wdist) * effective_speed
                    self.change_y = (wdy / wdist) * effective_speed
                    return

        # Reposicionamiento en diagonales tratando de evitar al jugador
        if dist < 265.0:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=True)
            self.change_x = vx * effective_speed * 1.12
            self.change_y = vy * effective_speed * 1.12
        elif dist > 500.0:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=False)
            self.change_x = vx * effective_speed
            self.change_y = vy * effective_speed
        else:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=True)
            self.change_x = vx * effective_speed * 0.45
            self.change_y = vy * effective_speed * 0.45
        self.apply_separation(all_enemies, min_dist=72.0, strength=0.90)

        if has_los and self.state_timer <= 0:
            self.state = "aiming"
            self.state_timer = self.aim_duration
            self.aim_angle = math.atan2(dy, dx)
            self.laser_end = _raycast_to_wall(self.center_x, self.center_y, math.cos(self.aim_angle), math.sin(self.aim_angle), room, max_dist=960.0)

    def draw_telegraph(self):
        if self.state != "aiming":
            return
        locked = self.state_timer <= self.lock_window
        col = (255, 55, 55, 240) if locked else (255, 195, 70, 175)
        w = 3.2 if locked else 1.8
        arcade.draw_line(self.center_x, self.center_y, self.laser_end[0], self.laser_end[1], col, w)
        if locked:
            arcade.draw_circle_filled(self.laser_end[0], self.laser_end[1], 6, (255, 80, 70, 230))

    def to_net_extra(self) -> dict | None:
        if self.state != "aiming":
            return None
        return {
            "k": "laser",
            "ex": round(self.laser_end[0], 1),
            "ey": round(self.laser_end[1], 1),
            "lk": self.state_timer <= self.lock_window,
        }


class JuggernautEnemy(Enemy):
    """Tanque de Espada Pesada: mucha vida, lento, resistente al empuje y devastador tajo en cono."""

    def __init__(self, x: float, y: float, **kwargs):
        kwargs["enemy_type"] = "juggernaut"
        super().__init__(x, y, **kwargs)
        _apply_custom_texture(self, "juggernaut", display_size=64, hitbox_size=30)

        self.hp = max(85, int(round(self.hp * 2.65)))
        self.max_hp = self.hp
        self.speed = round(self.speed * 0.58, 2)
        self.contact_damage = max(18, int(round(self.contact_damage * 1.35)))
        self.cleave_damage = max(28, int(round(self.contact_damage * 1.65)))
        self.knockback_resistance = 0.25

        # Cono de espadón mucho más amplio y largo (no necesita pegarse para golpear)
        self.cleave_radius = 165.0
        self.cleave_half_arc = math.radians(74.0)
        self.state = "chase"  # chase | windup | swing
        self.state_timer = 0.0
        self.swing_cooldown = 0.5
        self.swing_angle = 0.0
        self._cleave_applied = False

    def update_status(self, delta_time: float) -> bool:
        if self.swing_cooldown > 0:
            self.swing_cooldown = max(0.0, self.swing_cooldown - delta_time)
        if self.state_timer > 0:
            self.state_timer = max(0.0, self.state_timer - delta_time)
        return super().update_status(delta_time)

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

        if self.state == "windup":
            self.change_x = self.change_y = 0
            if self.state_timer <= 0:
                self.state = "swing"
                self.state_timer = 0.22
                self._cleave_applied = False
                self.trigger_attack_animation(0.26)
                if vfx:
                    vfx.add_shake(4.5, 0.16)
                    fx = self.center_x + math.cos(self.swing_angle) * 56
                    fy = self.center_y + math.sin(self.swing_angle) * 56
                    vfx.burst(fx, fy, (255, 85, 65), count=10, speed=145, size=10, lifetime=0.25)
            return

        if self.state == "swing":
            self.change_x = self.change_y = 0
            if not self._cleave_applied and players is not None and damage_callback is not None:
                self._cleave_applied = True
                for p in players:
                    if not p.is_alive:
                        continue
                    pdx = p.center_x - self.center_x
                    pdy = p.center_y - self.center_y
                    pdist = math.hypot(pdx, pdy)
                    if pdist <= self.cleave_radius:
                        ang = math.atan2(pdy, pdx)
                        diff = abs((ang - self.swing_angle + math.pi) % math.tau - math.pi)
                        if diff <= self.cleave_half_arc:
                            damage_callback(p, self.cleave_damage, burst_color=(255, 60, 55), shake=7.0)
            if self.state_timer <= 0:
                self.state = "chase"
                self.swing_cooldown = 1.45
            return

        # Persecución lenta en líneas rectas + iniciar tajo desde media distancia
        if dist < 152.0 and self.swing_cooldown <= 0:
            self.state = "windup"
            self.state_timer = 0.62
            self.swing_angle = math.atan2(dy, dx)
            self.facing_right = dx >= 0
            self.change_x = self.change_y = 0
            return

        effective_speed = self.speed * (0.60 if self.status == "enredado" else 1.0)
        has_los = True if room is None else room.has_line_of_sight(self.center_x, self.center_y, target_x, target_y)
        if room is not None and not has_los:
            wp = room.get_next_path_target(self.center_x, self.center_y, target_x, target_y)
            if wp is not None:
                wdx, wdy = wp[0] - self.center_x, wp[1] - self.center_y
                wdist = math.hypot(wdx, wdy)
                if wdist > 1e-3:
                    self.change_x = (wdx / wdist) * effective_speed
                    self.change_y = (wdy / wdist) * effective_speed
                    self.apply_separation(all_enemies, min_dist=70.0, strength=0.72)
                    return

        if dist > 1e-3:
            vx, vy = self._pick_straight_line_step(dx, dy, effective_speed)
            self.change_x = vx
            self.change_y = vy
            self.apply_separation(all_enemies, min_dist=70.0, strength=0.72)

    def draw_telegraph(self):
        if self.state not in ("windup", "swing"):
            return
        prog = 1.0 - (self.state_timer / 0.62) if self.state == "windup" else 1.0
        _draw_cleave_cone(
            self.center_x,
            self.center_y,
            self.swing_angle,
            self.cleave_radius,
            self.cleave_half_arc,
            is_swing=(self.state == "swing"),
            progress=max(0.0, min(1.0, prog)),
        )

    def to_net_extra(self) -> dict | None:
        if self.state not in ("windup", "swing"):
            return None
        prog = 1.0 - (self.state_timer / 0.62) if self.state == "windup" else 1.0
        return {
            "k": "cleave",
            "a": round(self.swing_angle, 3),
            "r": self.cleave_radius,
            "ha": round(self.cleave_half_arc, 3),
            "sw": self.state == "swing",
            "p": round(max(0.0, min(1.0, prog)), 2),
        }


class ChargerEnemy(Enemy):
    """Toro / Minotauro de Embestida: telegrafía su línea, embiste a gran velocidad y queda aturdido si choca muro."""

    def __init__(self, x: float, y: float, **kwargs):
        kwargs["enemy_type"] = "charger"
        super().__init__(x, y, **kwargs)
        _apply_custom_texture(self, "charger", display_size=58, hitbox_size=28)

        self.hp = max(65, int(round(self.hp * 1.85)))
        self.max_hp = self.hp
        self.speed = round(self.speed * 0.78, 2)
        self.contact_damage = max(16, int(round(self.contact_damage * 1.15)))
        self.charge_damage = max(26, int(round(self.contact_damage * 1.75)))
        self.knockback_resistance = 0.45

        self.state = "stalk"  # stalk | telegraph | charging | stunned
        self.state_timer = 0.0
        self.charge_cooldown = random.uniform(0.8, 1.5)
        self.charge_dx = 1.0
        self.charge_dy = 0.0
        self.lane_end = (x, y)
        self._stun_spin = 0.0
        self._hit_during_charge: set[int] = set()

    def update_status(self, delta_time: float) -> bool:
        if self.charge_cooldown > 0:
            self.charge_cooldown = max(0.0, self.charge_cooldown - delta_time)
        if self.state_timer > 0:
            self.state_timer = max(0.0, self.state_timer - delta_time)
        if self.state == "stunned":
            self._stun_spin += delta_time * 6.5
            self.damage_taken_mult = 1.5
        else:
            self.damage_taken_mult = 1.0
        return super().update_status(delta_time)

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

        if self.state == "stunned":
            self.change_x = self.change_y = 0
            if self.state_timer <= 0:
                self.state = "stalk"
                self.charge_cooldown = 1.65
                self.damage_taken_mult = 1.0
            return

        if self.state == "telegraph":
            self.change_x = self.change_y = 0
            if self.state_timer <= 0:
                self.state = "charging"
                self.state_timer = 0.95
                self._hit_during_charge.clear()
                self.trigger_attack_animation(0.35)
                if vfx:
                    vfx.burst(self.center_x, self.center_y, (255, 170, 55), count=8, speed=110, size=9, lifetime=0.22)
            return

        if self.state == "charging":
            charge_spd = min(10.5, max(5.8, self.speed * 3.35))
            self.change_x = self.charge_dx * charge_spd
            self.change_y = self.charge_dy * charge_spd
            self.facing_right = self.charge_dx >= 0

            # Verificar impacto contra jugadores durante la embestida
            if players is not None and damage_callback is not None:
                for p in players:
                    if not p.is_alive or p.player_id in self._hit_during_charge:
                        continue
                    if math.hypot(p.center_x - self.center_x, p.center_y - self.center_y) < 38.0:
                        self._hit_during_charge.add(p.player_id)
                        damage_callback(p, self.charge_damage, burst_color=(255, 145, 45), shake=7.5)

            # Verificar si en el siguiente paso choca con un muro/pilar -> ¡Aturdido!
            probe_x = self.center_x + self.charge_dx * (charge_spd + 12.0)
            probe_y = self.center_y + self.charge_dy * (charge_spd + 12.0)
            max_w = getattr(room, "pixel_width", SCREEN_WIDTH) if room is not None else SCREEN_WIDTH
            max_h = getattr(room, "pixel_height", SCREEN_HEIGHT) if room is not None else SCREEN_HEIGHT
            hit_wall = (
                probe_x < TILE_SIZE or probe_x > max_w - TILE_SIZE
                or probe_y < TILE_SIZE or probe_y > max_h - TILE_SIZE
                or (room is not None and room._to_cell(probe_x, probe_y) in room.blocked_cells)
            )
            if hit_wall:
                self.state = "stunned"
                self.state_timer = 1.35
                self.change_x = self.change_y = 0
                self.damage_taken_mult = 1.5
                if vfx:
                    vfx.add_shake(5.5, 0.2)
                    vfx.burst(self.center_x, self.center_y, arcade.color.GOLD, count=12, speed=140, size=10, lifetime=0.35)
                    vfx.spawn_text("¡ATURDIDO! x1.5", self.center_x, self.top + 16, arcade.color.GOLD, 11, lifetime=1.1)
                return

            if self.state_timer <= 0:
                self.state = "stalk"
                self.charge_cooldown = 1.85
            return

        # Modo acecho: acercarse hasta < 360px con línea de visión y preparar embestida
        has_los = True if room is None else room.has_line_of_sight(self.center_x, self.center_y, target_x, target_y)
        if has_los and 65.0 < dist < 370.0 and self.charge_cooldown <= 0:
            self.state = "telegraph"
            self.state_timer = 0.65
            self.charge_dx = dx / dist
            self.charge_dy = dy / dist
            self.facing_right = self.charge_dx >= 0
            self.lane_end = _raycast_to_wall(self.center_x, self.center_y, self.charge_dx, self.charge_dy, room, max_dist=420.0)
            self.change_x = self.change_y = 0
            return

        effective_speed = self.speed * (0.55 if self.status == "enredado" else 1.0)
        if room is not None and not has_los:
            wp = room.get_next_path_target(self.center_x, self.center_y, target_x, target_y)
            if wp is not None:
                wdx, wdy = wp[0] - self.center_x, wp[1] - self.center_y
                wdist = math.hypot(wdx, wdy)
                if wdist > 1e-3:
                    self.change_x = (wdx / wdist) * effective_speed
                    self.change_y = (wdy / wdist) * effective_speed
                    return

        if dist > 1e-3:
            vx, vy = self._pick_straight_line_step(dx, dy, effective_speed)
            self.change_x = vx
            self.change_y = vy
            self.apply_separation(all_enemies, min_dist=66.0, strength=0.75)

    def draw_telegraph(self):
        if self.state == "telegraph":
            _draw_charge_lane(self.center_x, self.center_y, self.lane_end[0], self.lane_end[1])
        elif self.state == "stunned":
            _draw_stun_stars(self.center_x, self.top + 14, self._stun_spin)

    def to_net_extra(self) -> dict | None:
        if self.state == "telegraph":
            return {"k": "charge", "ex": round(self.lane_end[0], 1), "ey": round(self.lane_end[1], 1)}
        if self.state == "stunned":
            return {"k": "stun", "sp": round(self._stun_spin, 2)}
        return None


class ArcanistEnemy(Enemy):
    """Arcanista de Ráfagas: dispara abanicos de 3–4 orbes arcanos y se teletransporta si te acercas demasiado."""

    def __init__(self, x: float, y: float, stage: int = 1, **kwargs):
        kwargs["enemy_type"] = "arcanist"
        super().__init__(x, y, **kwargs)
        _apply_custom_texture(self, "arcanist", display_size=52, hitbox_size=24)

        self.stage = stage
        self.hp = max(40, int(round(self.hp * 1.12)))
        self.max_hp = self.hp
        self.speed = round(self.speed * 0.90, 2)
        self.proj_damage = max(14, int(round(self.proj_damage * 0.95)))
        self.proj_speed = round(self.proj_speed * 1.05, 2)

        self.cast_interval = max(1.45, 2.55 / max(1.0, kwargs.get("speed_scale", 1.0) * 0.85))
        self.cast_cooldown = random.uniform(0.6, 1.3)
        self.charge_timer = 0.0
        self.blink_cooldown = 1.5
        self._casting = False

    def update_status(self, delta_time: float) -> bool:
        if self.cast_cooldown > 0:
            self.cast_cooldown = max(0.0, self.cast_cooldown - delta_time)
        if self.blink_cooldown > 0:
            self.blink_cooldown = max(0.0, self.blink_cooldown - delta_time)
        if self.charge_timer > 0:
            self.charge_timer = max(0.0, self.charge_timer - delta_time)
        return super().update_status(delta_time)

    def _try_arcane_blink(self, target_x: float, target_y: float, room, vfx=None) -> bool:
        if room is None:
            return False
        best = None
        best_score = -1.0
        for _ in range(18):
            col = random.randint(2, room.grid_cols - 3)
            row = random.randint(2, room.grid_rows - 3)
            if (col, row) in room.blocked_cells:
                continue
            cx = col * TILE_SIZE + TILE_SIZE / 2.0
            cy = row * TILE_SIZE + TILE_SIZE / 2.0
            d_target = math.hypot(cx - target_x, cy - target_y)
            d_self = math.hypot(cx - self.center_x, cy - self.center_y)
            if 180.0 <= d_target <= 360.0 and d_self >= 110.0:
                score = d_target
                if score > best_score:
                    best_score = score
                    best = (cx, cy)
        if best is None:
            return False
        if vfx:
            vfx.burst(self.center_x, self.center_y, (130, 170, 255), count=10, speed=120, size=9, lifetime=0.28)
        self.center_x, self.center_y = best
        if vfx:
            vfx.ring_burst(self.center_x, self.center_y, (120, 225, 255), count=12, speed=130, size=9)
        self.blink_cooldown = 4.6
        return True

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
        if dist < 1e-4:
            self.change_x = self.change_y = 0
            return

        # Teletransporte arcano si un jugador se pega demasiado
        if dist < 108.0 and self.blink_cooldown <= 0 and not self._casting:
            if self._try_arcane_blink(target_x, target_y, room, vfx=vfx):
                self.change_x = self.change_y = 0
                return

        if self._casting:
            self.change_x = self.change_y = 0
            self.facing_right = dx >= 0
            if self.charge_timer <= 0:
                self._casting = False
                self.cast_cooldown = self.cast_interval
                if enemy_projectiles is not None:
                    base_ang = math.atan2(dy, dx)
                    spread = (-0.42, -0.14, 0.14, 0.42) if self.stage >= 4 else (-0.31, 0.0, 0.31)
                    for off in spread:
                        ang = base_ang + off
                        enemy_projectiles.append(
                            EnemyProjectile(
                                self.center_x,
                                self.center_y,
                                self.center_x + math.cos(ang) * 160,
                                self.center_y + math.sin(ang) * 160,
                                speed=self.proj_speed,
                                damage=self.proj_damage,
                                size=max(22, self.proj_size - 4),
                                kind="arcane",
                            )
                        )
                    self.trigger_attack_animation(0.25)
                    if vfx:
                        vfx.burst(self.center_x, self.center_y, (115, 225, 255), count=8, speed=110, size=8, lifetime=0.2)
            return

        effective_speed = self.speed * (0.55 if self.status == "enredado" else 1.0)
        has_los = True if room is None else room.has_line_of_sight(self.center_x, self.center_y, target_x, target_y)
        if room is not None and not has_los:
            wp = room.get_next_path_target(self.center_x, self.center_y, target_x, target_y)
            if wp is not None:
                wdx, wdy = wp[0] - self.center_x, wp[1] - self.center_y
                wdist = math.hypot(wdx, wdy)
                if wdist > 1e-3:
                    self.change_x = (wdx / wdist) * effective_speed
                    self.change_y = (wdy / wdist) * effective_speed
                    return

        # Arcanista (mago): se mueve en diagonales evitando al jugador
        if dist < 225.0:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=True)
            self.change_x = vx * effective_speed * 1.10
            self.change_y = vy * effective_speed * 1.10
        elif dist > 355.0:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=False)
            self.change_x = vx * effective_speed * 0.98
            self.change_y = vy * effective_speed * 0.98
        else:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=True)
            self.change_x = vx * effective_speed * 0.55
            self.change_y = vy * effective_speed * 0.55
        self.apply_separation(all_enemies, min_dist=70.0, strength=0.90)

        if has_los and self.cast_cooldown <= 0:
            self._casting = True
            self.charge_timer = 0.42
            self.change_x = self.change_y = 0

    def draw_telegraph(self):
        if self._casting:
            r = 26.0 + 14.0 * (1.0 - self.charge_timer / 0.42)
            arcade.draw_circle_outline(self.center_x, self.center_y, r, (120, 230, 255, 225), 2.5)

    def to_net_extra(self) -> dict | None:
        if not self._casting:
            return None
        return {"k": "cast", "p": round(1.0 - self.charge_timer / 0.42, 2)}


class KamikazeEnemy(Enemy):
    """Enemigo Kamikaze: muy rápido, muy poca vida; al alcanzarte enciende su mecha y explota en área."""

    BLAST_RADIUS = 118.0
    FUSE_DURATION = 0.46

    def __init__(self, x: float, y: float, **kwargs):
        kwargs["enemy_type"] = "kamikaze"
        super().__init__(x, y, **kwargs)
        _apply_custom_texture(self, "kamikaze", display_size=44, hitbox_size=22)

        # Muy poca vida (1-2 golpes) y velocidad alta (con tope justo en stages altos)
        self.hp = max(18, int(round(self.hp * 0.42)))
        self.max_hp = self.hp
        self.speed = min(5.8, round(self.speed * 1.56, 2))
        self.blast_damage = max(26, int(round(self.contact_damage * 2.05)))
        self.contact_damage = 0  # Su amenaza es la detonación en área, no contacto instantáneo sin aviso

        self.priming = False
        self.fuse_timer = self.FUSE_DURATION
        self.exploded = False
        self._pulse_t = 0.0

    def update_status(self, delta_time: float) -> bool:
        self._pulse_t += delta_time
        if self.priming:
            self.fuse_timer = max(0.0, self.fuse_timer - delta_time)
            # Parpadeo intenso al cargar detonación
            self.color = (255, 110, 80) if int(self._pulse_t * 24) % 2 == 0 else (255, 245, 175)
        return super().update_status(delta_time)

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
        if self.exploded:
            self.change_x = self.change_y = 0
            return

        dx = target_x - self.center_x
        dy = target_y - self.center_y
        dist = math.hypot(dx, dy)
        effective_speed = self.speed * (0.55 if self.status == "enredado" else 1.0)

        # Activar mecha cuando se aproxima lo suficiente al jugador
        if not self.priming and dist <= 82.0:
            self.priming = True
            self.fuse_timer = self.FUSE_DURATION
            if vfx:
                vfx.spawn_text("¡BOOM!", self.center_x, self.top + 14, (255, 120, 60), 11, lifetime=0.45)

        if self.priming:
            # Sigue acercándose levemente mientras cuenta atrás la explosión
            if dist > 10.0:
                self.change_x = (dx / dist) * effective_speed * 0.58
                self.change_y = (dy / dist) * effective_speed * 0.58
            else:
                self.change_x = self.change_y = 0

            if self.fuse_timer <= 0.0:
                self.exploded = True
                self.hp = 0  # Se autodestruye al explotar
                if vfx:
                    vfx.add_shake(8.0, 0.28)
                    vfx.ring_burst(self.center_x, self.center_y, (255, 95, 35), count=22, speed=220, size=14)
                    vfx.burst(self.center_x, self.center_y, (255, 225, 95), count=16, speed=175, size=11, lifetime=0.35)
                    vfx.spawn_text("¡EXPLOSIÓN!", self.center_x, self.top + 16, (255, 90, 45), 13, lifetime=0.9)
                if players is not None and damage_callback is not None:
                    for p in players:
                        if p.is_alive and math.hypot(p.center_x - self.center_x, p.center_y - self.center_y) <= self.BLAST_RADIUS:
                            damage_callback(p, self.blast_damage, burst_color=(255, 85, 35), shake=8.5)
            return

        # Carrera frenética hacia el jugador (con BFS si hay pilares y ligero ángulo individual)
        has_los = True if room is None else room.has_line_of_sight(self.center_x, self.center_y, target_x, target_y)
        if room is not None and not has_los:
            wp = room.get_next_path_target(self.center_x, self.center_y, target_x, target_y)
            if wp is not None:
                wdx, wdy = wp[0] - self.center_x, wp[1] - self.center_y
                wdist = math.hypot(wdx, wdy)
                if wdist > 1e-3:
                    self.change_x = (wdx / wdist) * effective_speed
                    self.change_y = (wdy / wdist) * effective_speed
                    self.apply_separation(all_enemies, min_dist=44.0, strength=0.65)
                    return

        if dist > 1e-3:
            ang = math.atan2(dy, dx) + self._flank_angle * min(0.45, dist / 320.0)
            self.change_x = math.cos(ang) * effective_speed
            self.change_y = math.sin(ang) * effective_speed
            self.apply_separation(all_enemies, min_dist=44.0, strength=0.65)

    def draw_telegraph(self):
        if not self.priming:
            return
        prog = 1.0 - (self.fuse_timer / self.FUSE_DURATION)
        _draw_kamikaze_blast(self.center_x, self.center_y, self.BLAST_RADIUS, max(0.0, min(1.0, prog)))

    def to_net_extra(self) -> dict | None:
        if not self.priming:
            return None
        prog = 1.0 - (self.fuse_timer / self.FUSE_DURATION)
        return {"k": "boom", "r": self.BLAST_RADIUS, "p": round(max(0.0, min(1.0, prog)), 2)}


class SlimeEnemy(Enemy):
    """Slime Gelatinoso Rebotador: grande al inicio; al morir se divide en 2 medianos y cada uno en 2 pequeños (4) más rápidos."""

    TIER_CONFIG = {
        # tier: (display_size, hitbox_size, hp_mult, speed_mult, dmg_mult)
        0: (70, 36, 1.65, 1.22, 1.15),  # Grande (1)
        1: (50, 26, 0.80, 1.58, 0.85),  # Mediano (2) — rebota más rápido
        2: (34, 18, 0.36, 1.98, 0.65),  # Pequeño (4) — rebota rapidísimo pero balanceado en Stage 7
    }

    def __init__(self, x: float, y: float, split_tier: int = 0, initial_angle: float | None = None, **kwargs):
        kwargs["enemy_type"] = "slime"
        self._init_kwargs = dict(kwargs)
        super().__init__(x, y, **kwargs)
        self.split_tier = max(0, min(2, int(split_tier)))

        disp_sz, hb_sz, hp_m, spd_m, dmg_m = self.TIER_CONFIG[self.split_tier]
        _apply_custom_texture(self, "slime", display_size=disp_sz, hitbox_size=hb_sz)

        self.hp = max(18, int(round(self.hp * hp_m)))
        self.max_hp = self.hp
        self.speed = min(5.6, round(self.speed * spd_m, 2))
        self.contact_damage = max(8, int(round(self.contact_damage * dmg_m)))
        self.knockback_resistance = 0.60 if self.split_tier == 0 else 0.95

        ang = initial_angle if initial_angle is not None else random.choice((0.68, 2.46, 3.82, 5.60)) + random.uniform(-0.22, 0.22)
        self.bounce_vx = math.cos(ang) * self.speed
        self.bounce_vy = math.sin(ang) * self.speed
        self._prev_x = x
        self._prev_y = y
        self._bounces = 0
        self._squish_t = random.uniform(0.0, 6.28)
        self.did_split = False

    def update_status(self, delta_time: float) -> bool:
        self._squish_t += delta_time * (6.0 + self.split_tier * 3.0)
        return super().update_status(delta_time)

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
        spd_factor = 0.62 if self.status == "enredado" else 1.0
        target_spd = self.speed * spd_factor

        # Detectar rebote contra muros o pilares (tanto por bloqueo en frame previo como por sonda adelante)
        bounced = False
        moved_x = self.center_x - self._prev_x
        moved_y = self.center_y - self._prev_y
        self._prev_x, self._prev_y = self.center_x, self.center_y

        max_w = getattr(room, "pixel_width", SCREEN_WIDTH) if room is not None else SCREEN_WIDTH
        max_h = getattr(room, "pixel_height", SCREEN_HEIGHT) if room is not None else SCREEN_HEIGHT
        margin = TILE_SIZE + self.width * 0.35

        # Rebote eje X
        nx = self.center_x + self.bounce_vx * 2.2
        hit_x = (
            (abs(self.bounce_vx) > 0.3 and abs(moved_x) < abs(self.bounce_vx) * 0.25)
            or nx < margin or nx > max_w - margin
            or (room is not None and room._to_cell(nx, self.center_y) in room.blocked_cells)
        )
        if hit_x:
            self.bounce_vx = -self.bounce_vx
            bounced = True

        # Rebote eje Y
        ny = self.center_y + self.bounce_vy * 2.2
        hit_y = (
            (abs(self.bounce_vy) > 0.3 and abs(moved_y) < abs(self.bounce_vy) * 0.25)
            or ny < margin or ny > max_h - margin
            or (room is not None and room._to_cell(self.center_x, ny) in room.blocked_cells)
        )
        if hit_y:
            self.bounce_vy = -self.bounce_vy
            bounced = True

        if bounced:
            self._bounces += 1
            # Cada 2 rebotes, sesgar levemente el ángulo hacia el jugador para mantener presión constante
            if self._bounces % 2 == 0:
                pdx = target_x - self.center_x
                pdy = target_y - self.center_y
                pdist = max(1e-4, math.hypot(pdx, pdy))
                cur_len = max(1e-4, math.hypot(self.bounce_vx, self.bounce_vy))
                bx = (self.bounce_vx / cur_len) * 0.72 + (pdx / pdist) * 0.28
                by = (self.bounce_vy / cur_len) * 0.72 + (pdy / pdist) * 0.28
                blen = max(1e-4, math.hypot(bx, by))
                self.bounce_vx = (bx / blen) * self.speed
                self.bounce_vy = (by / blen) * self.speed
            if vfx:
                vfx.burst(self.center_x, self.center_y, (72, 235, 118), count=3, speed=65, size=6, lifetime=0.18)

        # Normalizar a la velocidad real del tier
        cur = max(1e-4, math.hypot(self.bounce_vx, self.bounce_vy))
        self.change_x = (self.bounce_vx / cur) * target_spd
        self.change_y = (self.bounce_vy / cur) * target_spd
        self.facing_right = self.change_x >= 0

    def spawn_split_children(self, room=None) -> list["SlimeEnemy"]:
        """Al morir un slime tier 0 o 1, engendra 2 hijos del siguiente tier que rebotan más rápido."""
        if self.did_split or self.split_tier >= 2:
            return []
        self.did_split = True
        next_tier = self.split_tier + 1
        base_ang = math.atan2(self.bounce_vy, self.bounce_vx)
        children: list[SlimeEnemy] = []
        max_w = getattr(room, "pixel_width", SCREEN_WIDTH) if room is not None else SCREEN_WIDTH
        max_h = getattr(room, "pixel_height", SCREEN_HEIGHT) if room is not None else SCREEN_HEIGHT

        for sign in (-1.0, 1.0):
            ang = base_ang + sign * 0.85
            cx = max(TILE_SIZE * 1.6, min(max_w - TILE_SIZE * 1.6, self.center_x + math.cos(ang) * 20.0))
            cy = max(TILE_SIZE * 1.6, min(max_h - TILE_SIZE * 1.6, self.center_y + math.sin(ang) * 20.0))
            if room is not None and room._to_cell(cx, cy) in room.blocked_cells:
                cx, cy = self.center_x, self.center_y
            child = SlimeEnemy(cx, cy, split_tier=next_tier, initial_angle=ang, **self._init_kwargs)
            children.append(child)
        return children


def _draw_kamikaze_blast(cx: float, cy: float, radius: float, progress: float):
    fill_r = radius * (0.25 + 0.75 * progress)
    arcade.draw_circle_filled(cx, cy, fill_r, (255, 70, 30, int(55 + 95 * progress)))
    arcade.draw_circle_outline(cx, cy, radius, (255, 195, 70, 235), 2.8)
    arcade.draw_circle_outline(cx, cy, fill_r, (255, 245, 190, 220), 2.0)


def _draw_cleave_cone(cx: float, cy: float, angle: float, radius: float, half_arc: float, is_swing: bool, progress: float):
    pts = [(cx, cy)]
    steps = 12
    for i in range(steps + 1):
        a = angle - half_arc + (2.0 * half_arc) * (i / steps)
        pts.append((cx + math.cos(a) * radius, cy + math.sin(a) * radius))
    fill_col = (255, 70, 50, 170) if is_swing else (220, 42, 42, int(45 + 90 * progress))
    line_col = (255, 220, 140, 245) if is_swing else (255, 95, 75, 215)
    arcade.draw_polygon_filled(pts, fill_col)
    arcade.draw_polygon_outline(pts, line_col, 3.0 if is_swing else 2.0)


def _draw_charge_lane(x1: float, y1: float, x2: float, y2: float):
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / dist * 20.0, dx / dist * 20.0
    quad = [(x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x2 - nx, y2 - ny), (x2 + nx, y2 + ny)]
    arcade.draw_polygon_filled(quad, (255, 145, 35, 65))
    arcade.draw_line(x1 + nx, y1 + ny, x2 + nx, y2 + ny, (255, 195, 75, 220), 2.0)
    arcade.draw_line(x1 - nx, y1 - ny, x2 - nx, y2 - ny, (255, 195, 75, 220), 2.0)
    arcade.draw_line(x1, y1, x2, y2, (255, 240, 175, 190), 2.0)


def _draw_stun_stars(cx: float, cy: float, spin: float):
    for i in range(3):
        a = spin + i * (math.tau / 3.0)
        sx = cx + math.cos(a) * 18.0
        sy = cy + math.sin(a) * 6.5
        arcade.draw_circle_filled(sx, sy, 4.2, arcade.color.GOLD)
        arcade.draw_circle_outline(sx, sy, 4.5, arcade.color.WHITE, 1.0)


def draw_enemy_telegraph_from_net(e: dict):
    """Dibuja los telégrafos de enemigos avanzados en OnlineClientView."""
    tel = e.get("tel")
    if not tel:
        return
    k = tel.get("k")
    ex_x, ex_y = e["x"], e["y"]
    if k == "laser":
        lk = bool(tel.get("lk", False))
        col = (255, 55, 55, 240) if lk else (255, 195, 70, 175)
        arcade.draw_line(ex_x, ex_y, tel["ex"], tel["ey"], col, 3.2 if lk else 1.8)
        if lk:
            arcade.draw_circle_filled(tel["ex"], tel["ey"], 6, (255, 80, 70, 230))
    elif k == "cleave":
        _draw_cleave_cone(
            ex_x,
            ex_y,
            tel.get("a", 0.0),
            tel.get("r", 165.0),
            float(tel.get("ha", math.radians(74.0))),
            is_swing=bool(tel.get("sw", False)),
            progress=float(tel.get("p", 0.5)),
        )
    elif k == "charge":
        _draw_charge_lane(ex_x, ex_y, tel["ex"], tel["ey"])
    elif k == "stun":
        _draw_stun_stars(ex_x, ex_y + 38, float(tel.get("sp", 0.0)))
    elif k == "cast":
        r = 26.0 + 14.0 * float(tel.get("p", 0.5))
        arcade.draw_circle_outline(ex_x, ex_y, r, (120, 230, 255, 225), 2.5)
    elif k == "boom":
        _draw_kamikaze_blast(ex_x, ex_y, float(tel.get("r", 118.0)), float(tel.get("p", 0.5)))
