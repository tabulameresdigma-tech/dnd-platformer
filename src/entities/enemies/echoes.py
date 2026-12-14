import math
import random
import arcade
from PIL import Image, ImageDraw
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, TILE_SIZE
from src.entities.enemy import Enemy, EnemyProjectile

ECHO_ENEMY_TYPES = {"mirage_imp", "ash_pyromancer", "void_acolyte", "mirror_sentinel"}

_ECHO_TEX_CACHE: dict[str, arcade.Texture] = {}


def get_echo_enemy_texture(enemy_type: str) -> arcade.Texture:
    """Texturas procedurales distintivas para los 4 enemigos Mini-Ecos de Jefes."""
    if enemy_type in _ECHO_TEX_CACHE:
        return _ECHO_TEX_CACHE[enemy_type]

    if enemy_type == "mirage_imp":
        # Diablillo de Espejismo (Eco de Umbrael): silueta índigo-eclipse con cuernos finos y corona solar dorada
        img = Image.new("RGBA", (54, 54), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((14, 43, 40, 51), fill=(12, 8, 22, 130))
        # Halo de eclipse dorado detrás de la cabeza
        d.ellipse((13, 5, 41, 33), outline=(236, 194, 82, 230), width=2)
        d.ellipse((16, 8, 38, 30), fill=(26, 18, 52, 255))
        # Alas sombrías pequeñas
        d.polygon([(14, 24), (3, 16), (8, 32), (16, 33)], fill=(54, 38, 96, 235), outline=(236, 194, 82, 180))
        d.polygon([(40, 24), (51, 16), (46, 32), (38, 33)], fill=(54, 38, 96, 235), outline=(236, 194, 82, 180))
        # Cuerpo estilizado
        d.polygon([(18, 44), (20, 22), (34, 22), (36, 44), (27, 40)], fill=(42, 30, 82, 255), outline=(145, 120, 220, 220))
        # Ojos dorados de eclipse
        d.ellipse((20, 15, 25, 20), fill=(255, 218, 102, 255))
        d.ellipse((29, 15, 34, 20), fill=(255, 218, 102, 255))
        tex = arcade.Texture(name="echo_mirage_imp_tex", image=img)

    elif enemy_type == "ash_pyromancer":
        # Piromante de Ceniza (Eco de Cineris): túnica carbonizada con brasas naranjas y bastón volcánico
        img = Image.new("RGBA", (58, 58), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((13, 46, 45, 55), fill=(28, 10, 6, 140))
        # Manto de ceniza con bordes ardientes
        d.polygon([(12, 48), (19, 20), (39, 20), (46, 48), (29, 44)], fill=(58, 34, 30, 255), outline=(255, 136, 48, 255))
        d.polygon([(21, 46), (25, 24), (33, 24), (37, 46)], fill=(195, 62, 26, 235))
        # Capucha volcánica + ojos brasa
        d.ellipse((19, 8, 39, 26), fill=(44, 24, 22, 255), outline=(255, 160, 65, 255), width=2)
        d.ellipse((23, 15, 28, 20), fill=(255, 210, 75, 255))
        d.ellipse((30, 15, 35, 20), fill=(255, 210, 75, 255))
        # Bastón de supernova
        d.line((46, 48, 46, 14), fill=(102, 62, 48, 255), width=3)
        d.ellipse((40, 6, 52, 18), fill=(255, 115, 32, 245), outline=(255, 242, 185, 255))
        d.ellipse((43, 9, 49, 15), fill=(255, 250, 215, 255))
        tex = arcade.Texture(name="echo_ash_pyromancer_tex", image=img)

    elif enemy_type == "void_acolyte":
        # Acólito del Vacío (Eco de Nihil): túnica púrpura abisal con anillo gravitatorio y núcleo negro
        img = Image.new("RGBA", (60, 60), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((14, 47, 46, 56), fill=(18, 6, 30, 145))
        # Túnica abisal flotante
        d.polygon([(14, 50), (20, 22), (40, 22), (46, 50), (30, 46)], fill=(38, 16, 62, 255), outline=(196, 108, 255, 245))
        d.polygon([(24, 46), (27, 25), (33, 25), (36, 46)], fill=(120, 48, 185, 225))
        # Rostro abisal sin rasgos salvo grieta violeta
        d.ellipse((20, 9, 40, 27), fill=(12, 6, 20, 255), outline=(205, 125, 255, 255), width=2)
        d.ellipse((25, 16, 35, 20), fill=(215, 130, 255, 255))
        # Mini agujero negro flotando sobre su mano
        d.ellipse((40, 16, 56, 32), fill=(135, 45, 205, 140), outline=(225, 155, 255, 250), width=2)
        d.ellipse((44, 20, 52, 28), fill=(6, 2, 12, 255))
        tex = arcade.Texture(name="echo_void_acolyte_tex", image=img)

    else:  # mirror_sentinel
        # Centinela Espejo (Eco de Aporía): guardián prismático plateado con escudo cristalino magenta
        img = Image.new("RGBA", (62, 62), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((11, 49, 51, 59), fill=(22, 12, 30, 145))
        # Armadura cristalina plateada
        d.polygon([(18, 48), (15, 22), (31, 14), (47, 22), (44, 48)], fill=(175, 182, 208, 255), outline=(245, 225, 255, 255))
        d.polygon([(24, 46), (24, 24), (38, 24), (38, 46)], fill=(115, 58, 138, 235))
        # Cabeza prismática romboidal
        d.polygon([(31, 4), (41, 16), (31, 27), (21, 16)], fill=(235, 242, 255, 255), outline=(225, 108, 245, 255))
        d.ellipse((27, 13, 35, 19), fill=(238, 118, 255, 255))
        # Escudo espejo lateral brillante
        d.polygon([(46, 16), (57, 24), (55, 44), (45, 48), (42, 32)], fill=(242, 195, 255, 235), outline=(255, 255, 255, 255))
        d.line((47, 20, 52, 42), fill=(255, 255, 255, 245), width=2)
        tex = arcade.Texture(name="echo_mirror_sentinel_tex", image=img)

    _ECHO_TEX_CACHE[enemy_type] = tex
    return tex


def _apply_echo_texture(enemy: Enemy, enemy_type: str, display_size: int, hitbox_size: int):
    tex_r = get_echo_enemy_texture(enemy_type)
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


class MirageImpEnemy(Enemy):
    """Eco de Umbrael: al ser herido crea 1 copia ilusoria de 1 HP; si cae el original, la ilusión se disipa."""

    def __init__(self, x: float, y: float, is_mirage_clone: bool = False, parent_imp=None, **kwargs):
        kwargs["enemy_type"] = "mirage_imp"
        self._init_kwargs = dict(kwargs)
        super().__init__(x, y, **kwargs)
        _apply_echo_texture(self, "mirage_imp", display_size=48, hitbox_size=22)

        self.is_mirage_clone = is_mirage_clone
        self.parent_imp = parent_imp
        self.active_clone: MirageImpEnemy | None = None
        self._pending_spawns: list[Enemy] = []

        if is_mirage_clone:
            self.hp = 1
            self.max_hp = 1
            self.alpha = 185  # Ligera pista visual de ilusión (como el eclipse de Umbrael)
            self.contact_damage = max(6, int(round(self.contact_damage * 0.6)))
            self.proj_damage = max(8, int(round(self.proj_damage * 0.65)))
            self.shoot_interval = 2.4
            self.shoot_cooldown = 0.85
            self.clone_lifetime = 9.0
        else:
            self.hp = max(45, int(round(self.hp * 1.10)))
            self.max_hp = self.hp
            self.speed = round(self.speed * 1.12, 2)
            self.shoot_interval = max(1.35, 2.25 / max(1.0, kwargs.get("speed_scale", 1.0) * 0.85))
            self.shoot_cooldown = random.uniform(0.6, 1.2)
            self.split_cooldown = 0.0
            self._split_requested = False

    def apply_element_hit(self, element: str, damage: int) -> bool:
        died = super().apply_element_hit(element, damage)
        if not self.is_mirage_clone and not died and self.split_cooldown <= 0:
            if self.active_clone is None or self.active_clone.hp <= 0:
                self._split_requested = True
        return died

    def update_status(self, delta_time: float) -> bool:
        if self.is_mirage_clone:
            self.clone_lifetime -= delta_time
            if self.clone_lifetime <= 0 or (self.parent_imp is not None and self.parent_imp.hp <= 0):
                self.hp = 0
                return True
        else:
            if self.split_cooldown > 0:
                self.split_cooldown = max(0.0, self.split_cooldown - delta_time)
            if self.active_clone is not None and self.active_clone.hp <= 0:
                self.active_clone = None
        return super().update_status(delta_time)

    def pop_pending_spawns(self, room=None) -> list[Enemy]:
        if not self._pending_spawns:
            return []
        out = list(self._pending_spawns)
        self._pending_spawns.clear()
        return out

    def _spawn_mirage_clone(self, room, vfx=None):
        max_w = getattr(room, "pixel_width", SCREEN_WIDTH) if room is not None else SCREEN_WIDTH
        max_h = getattr(room, "pixel_height", SCREEN_HEIGHT) if room is not None else SCREEN_HEIGHT
        ang = random.uniform(0.0, math.tau)
        # El original salta ligeramente a un lado y la ilusión aparece en el lado opuesto
        ox = max(TILE_SIZE * 1.8, min(max_w - TILE_SIZE * 1.8, self.center_x + math.cos(ang) * 44))
        oy = max(TILE_SIZE * 1.8, min(max_h - TILE_SIZE * 1.8, self.center_y + math.sin(ang) * 44))
        cx = max(TILE_SIZE * 1.8, min(max_w - TILE_SIZE * 1.8, self.center_x - math.cos(ang) * 52))
        cy = max(TILE_SIZE * 1.8, min(max_h - TILE_SIZE * 1.8, self.center_y - math.sin(ang) * 52))
        if room is not None and room._to_cell(ox, oy) not in room.blocked_cells:
            self.center_x, self.center_y = ox, oy
        if room is not None and room._to_cell(cx, cy) in room.blocked_cells:
            cx, cy = self.center_x, self.center_y

        clone = MirageImpEnemy(cx, cy, is_mirage_clone=True, parent_imp=self, **self._init_kwargs)
        self.active_clone = clone
        self._pending_spawns.append(clone)
        self.split_cooldown = 6.5
        if vfx:
            vfx.ring_burst(self.center_x, self.center_y, (236, 194, 82), count=10, speed=120, size=8)
            vfx.ring_burst(cx, cy, (145, 110, 235), count=10, speed=120, size=8)
            vfx.spawn_text("¡ESPEJISMO!", self.center_x, self.top + 14, (236, 194, 82), 11, lifetime=0.85)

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
        if not self.is_mirage_clone and self._split_requested:
            self._split_requested = False
            self._spawn_mirage_clone(room, vfx=vfx)

        dx = target_x - self.center_x
        dy = target_y - self.center_y
        dist = math.hypot(dx, dy)
        if dist < 1e-4:
            self.change_x = self.change_y = 0
            return

        effective_speed = self.speed * (0.55 if self.status == "enredado" else 1.0)
        has_los = True if room is None else room.has_line_of_sight(self.center_x, self.center_y, target_x, target_y)

        if dist < 185.0:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=True)
            self.change_x = vx * effective_speed * 1.12
            self.change_y = vy * effective_speed * 1.12
        elif dist > 325.0:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=False)
            self.change_x = vx * effective_speed
            self.change_y = vy * effective_speed
        else:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=True)
            self.change_x = vx * effective_speed * 0.65
            self.change_y = vy * effective_speed * 0.65
        self.apply_separation(all_enemies, min_dist=56.0, strength=0.80)

        if has_los and self.shoot_cooldown <= 0 and enemy_projectiles is not None:
            enemy_projectiles.append(
                EnemyProjectile(
                    self.center_x,
                    self.center_y,
                    target_x,
                    target_y,
                    speed=self.proj_speed * 1.05,
                    damage=self.proj_damage,
                    size=22,
                    kind="mage",
                )
            )
            self.shoot_cooldown = self.shoot_interval
            self.facing_right = target_x >= self.center_x
            self.trigger_attack_animation(0.20)

    def draw_telegraph(self):
        if self.is_mirage_clone:
            arcade.draw_circle_outline(self.center_x, self.center_y, 24, (170, 140, 255, 115), 1.5)

    def to_net_extra(self) -> dict | None:
        if self.is_mirage_clone:
            return {"k": "mirage_clone"}
        return None


class AshPyromancerEnemy(Enemy):
    """Eco de Cineris: conjura zonas de ceniza ardiente bajo los pies del jugador y evade en diagonal."""

    ZONE_RADIUS = 56.0
    ZONE_WARN = 0.78
    ZONE_DURATION = 3.0

    def __init__(self, x: float, y: float, **kwargs):
        kwargs["enemy_type"] = "ash_pyromancer"
        super().__init__(x, y, **kwargs)
        _apply_echo_texture(self, "ash_pyromancer", display_size=52, hitbox_size=24)

        self.hp = max(48, int(round(self.hp * 1.18)))
        self.max_hp = self.hp
        self.speed = round(self.speed * 0.96, 2)
        self.zone_damage = max(10, int(round(self.contact_damage * 0.85)))
        self.zone_cooldown = random.uniform(1.0, 1.8)
        self.shoot_cooldown = random.uniform(0.9, 1.6)
        self.shoot_interval = 2.6
        # Lista de zonas: {"x", "y", "warn", "dur", "tick"}
        self.ash_zones: list[dict] = []

    def update_status(self, delta_time: float) -> bool:
        if self.zone_cooldown > 0:
            self.zone_cooldown = max(0.0, self.zone_cooldown - delta_time)
        alive_zones = []
        for z in self.ash_zones:
            if z["warn"] > 0:
                z["warn"] = max(0.0, z["warn"] - delta_time)
                alive_zones.append(z)
            else:
                z["dur"] -= delta_time
                z["tick"] = max(0.0, z["tick"] - delta_time)
                if z["dur"] > 0:
                    alive_zones.append(z)
        self.ash_zones = alive_zones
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
        # Aplicar daño periódico de las zonas de ceniza activas
        if players is not None and damage_callback is not None:
            for z in self.ash_zones:
                if z["warn"] <= 0 and z["tick"] <= 0:
                    hit_any = False
                    for p in players:
                        if p.is_alive and math.hypot(p.center_x - z["x"], p.center_y - z["y"]) <= self.ZONE_RADIUS:
                            damage_callback(p, self.zone_damage, burst_color=(255, 115, 35), shake=3.5)
                            hit_any = True
                    if hit_any:
                        z["tick"] = 0.58

        dx = target_x - self.center_x
        dy = target_y - self.center_y
        dist = math.hypot(dx, dy)
        if dist < 1e-4:
            self.change_x = self.change_y = 0
            return

        effective_speed = self.speed * (0.55 if self.status == "enredado" else 1.0)
        has_los = True if room is None else room.has_line_of_sight(self.center_x, self.center_y, target_x, target_y)

        # Invocar zona de ceniza bajo el jugador
        if self.zone_cooldown <= 0 and len(self.ash_zones) < 2 and dist < 440.0:
            self.ash_zones.append({
                "x": target_x,
                "y": target_y,
                "warn": self.ZONE_WARN,
                "dur": self.ZONE_DURATION,
                "tick": 0.0,
            })
            self.zone_cooldown = 3.25
            self.facing_right = dx >= 0
            self.trigger_attack_animation(0.25)
            if vfx:
                vfx.burst(target_x, target_y, (255, 130, 40), count=6, speed=95, size=8, lifetime=0.25)

        if dist < 210.0:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=True)
            self.change_x = vx * effective_speed * 1.08
            self.change_y = vy * effective_speed * 1.08
        elif dist > 360.0:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=False)
            self.change_x = vx * effective_speed * 0.95
            self.change_y = vy * effective_speed * 0.95
        else:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=True)
            self.change_x = vx * effective_speed * 0.55
            self.change_y = vy * effective_speed * 0.55
        self.apply_separation(all_enemies, min_dist=68.0, strength=0.88)

        if has_los and self.shoot_cooldown <= 0 and enemy_projectiles is not None:
            enemy_projectiles.append(
                EnemyProjectile(
                    self.center_x,
                    self.center_y,
                    target_x,
                    target_y,
                    speed=self.proj_speed,
                    damage=self.proj_damage,
                    size=24,
                    kind="mage",
                )
            )
            self.shoot_cooldown = self.shoot_interval

    def draw_telegraph(self):
        for z in self.ash_zones:
            _draw_ash_zone(z["x"], z["y"], self.ZONE_RADIUS, z["warn"] > 0, z["warn"] / self.ZONE_WARN if z["warn"] > 0 else z["dur"] / self.ZONE_DURATION)

    def to_net_extra(self) -> dict | None:
        if not self.ash_zones:
            return None
        return {
            "k": "ash",
            "zs": [
                [
                    round(z["x"], 1),
                    round(z["y"], 1),
                    1 if z["warn"] > 0 else 0,
                    round(z["warn"] / self.ZONE_WARN if z["warn"] > 0 else z["dur"] / self.ZONE_DURATION, 2),
                ]
                for z in self.ash_zones
            ],
        }


class VoidAcolyteEnemy(Enemy):
    """Eco de Nihil: invoca un Mini-Pozo Gravitatorio que atrae a los jugadores (no instakill) y daña en el núcleo."""

    PULL_RADIUS = 170.0
    CORE_RADIUS = 28.0
    WELL_WARN = 0.68
    WELL_DURATION = 2.65
    PULL_FORCE = 148.0

    def __init__(self, x: float, y: float, **kwargs):
        kwargs["enemy_type"] = "void_acolyte"
        super().__init__(x, y, **kwargs)
        _apply_echo_texture(self, "void_acolyte", display_size=54, hitbox_size=24)

        self.hp = max(55, int(round(self.hp * 1.25)))
        self.max_hp = self.hp
        self.speed = round(self.speed * 0.94, 2)
        self.core_damage = max(14, int(round(self.contact_damage * 1.15)))
        self.well_cooldown = random.uniform(1.1, 1.9)
        self.well: dict | None = None  # {"x", "y", "warn", "dur", "ang", "tick"}

    def update_status(self, delta_time: float) -> bool:
        if self.well_cooldown > 0:
            self.well_cooldown = max(0.0, self.well_cooldown - delta_time)
        if self.well is not None:
            self.well["ang"] += delta_time * 4.2
            if self.well["warn"] > 0:
                self.well["warn"] = max(0.0, self.well["warn"] - delta_time)
            else:
                self.well["dur"] -= delta_time
                self.well["tick"] = max(0.0, self.well["tick"] - delta_time)
                if self.well["dur"] <= 0:
                    self.well = None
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
        # Aplicar atracción suave + daño del núcleo del mini-pozo
        if self.well is not None and self.well["warn"] <= 0 and players is not None:
            wx, wy = self.well["x"], self.well["y"]
            for p in players:
                if not p.is_alive:
                    continue
                pdx = wx - p.center_x
                pdy = wy - p.center_y
                pdist = math.hypot(pdx, pdy)
                if 6.0 < pdist <= self.PULL_RADIUS:
                    falloff = 1.0 - (pdist / self.PULL_RADIUS) * 0.55
                    step = self.PULL_FORCE * falloff * delta_time
                    nx = p.center_x + (pdx / pdist) * step
                    ny = p.center_y + (pdy / pdist) * step
                    if room is None or room._to_cell(nx, ny) not in room.blocked_cells:
                        p.center_x, p.center_y = nx, ny
                if pdist <= self.CORE_RADIUS and self.well["tick"] <= 0 and damage_callback is not None:
                    damage_callback(p, self.core_damage, burst_color=(196, 108, 255), shake=4.5)
                    self.well["tick"] = 0.65

        dx = target_x - self.center_x
        dy = target_y - self.center_y
        dist = math.hypot(dx, dy)
        if dist < 1e-4:
            self.change_x = self.change_y = 0
            return

        # Invocar Mini-Pozo cerca del jugador
        if self.well is None and self.well_cooldown <= 0 and dist < 440.0:
            # Colocar ligeramente adelantado/cerca del jugador para obligarlo a rodearlo
            max_w = getattr(room, "pixel_width", SCREEN_WIDTH) if room is not None else SCREEN_WIDTH
            max_h = getattr(room, "pixel_height", SCREEN_HEIGHT) if room is not None else SCREEN_HEIGHT
            wx = max(TILE_SIZE * 2.0, min(max_w - TILE_SIZE * 2.0, target_x))
            wy = max(TILE_SIZE * 2.0, min(max_h - TILE_SIZE * 2.0, target_y))
            self.well = {"x": wx, "y": wy, "warn": self.WELL_WARN, "dur": self.WELL_DURATION, "ang": 0.0, "tick": 0.0}
            self.well_cooldown = 4.35
            self.facing_right = dx >= 0
            self.trigger_attack_animation(0.28)
            if vfx:
                vfx.ring_burst(wx, wy, (196, 108, 255), count=10, speed=110, size=9)

        effective_speed = self.speed * (0.55 if self.status == "enredado" else 1.0)
        if dist < 215.0:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=True)
            self.change_x = vx * effective_speed * 1.08
            self.change_y = vy * effective_speed * 1.08
        elif dist > 365.0:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=False)
            self.change_x = vx * effective_speed * 0.95
            self.change_y = vy * effective_speed * 0.95
        else:
            vx, vy = self._pick_diagonal_step(dx, dy, room, evade=True)
            self.change_x = vx * effective_speed * 0.55
            self.change_y = vy * effective_speed * 0.55
        self.apply_separation(all_enemies, min_dist=70.0, strength=0.88)

    def draw_telegraph(self):
        if self.well is not None:
            _draw_mini_void_well(
                self.well["x"],
                self.well["y"],
                self.PULL_RADIUS,
                self.CORE_RADIUS,
                is_warn=(self.well["warn"] > 0),
                ang=self.well["ang"],
            )

    def to_net_extra(self) -> dict | None:
        if self.well is None:
            return None
        return {
            "k": "void",
            "wx": round(self.well["x"], 1),
            "wy": round(self.well["y"], 1),
            "w": 1 if self.well["warn"] > 0 else 0,
            "a": round(self.well["ang"], 2),
        }


class MirrorSentinelEnemy(Enemy):
    """Eco de Aporía: alterna Fase Abierta y Escudo Espejo que refleja los hechizos a distancia de vuelta al jugador."""

    OPEN_DURATION = 3.0
    WARN_DURATION = 0.45
    MIRROR_DURATION = 2.25

    def __init__(self, x: float, y: float, **kwargs):
        kwargs["enemy_type"] = "mirror_sentinel"
        super().__init__(x, y, **kwargs)
        _apply_echo_texture(self, "mirror_sentinel", display_size=56, hitbox_size=26)

        self.hp = max(70, int(round(self.hp * 1.72)))
        self.max_hp = self.hp
        self.speed = round(self.speed * 0.72, 2)
        self.knockback_resistance = 0.45

        self.mirror_state = "open"  # open | warn | mirror
        self.state_timer = random.uniform(1.4, 2.6)
        self.shoot_cooldown = 1.2
        self._spin = 0.0

    @property
    def is_reflecting_spells(self) -> bool:
        return self.mirror_state == "mirror"

    def apply_element_hit(self, element: str, damage: int) -> bool:
        # Los ataques melee/rayo no se reflejan, pero el escudo reduce 50% de daño mientras está activo
        if self.mirror_state == "mirror":
            damage = max(1, int(round(damage * 0.50)))
        return super().apply_element_hit(element, damage)

    def update_status(self, delta_time: float) -> bool:
        self._spin += delta_time * 3.5
        self.state_timer -= delta_time
        if self.state_timer <= 0:
            if self.mirror_state == "open":
                self.mirror_state = "warn"
                self.state_timer = self.WARN_DURATION
            elif self.mirror_state == "warn":
                self.mirror_state = "mirror"
                self.state_timer = self.MIRROR_DURATION
            else:
                self.mirror_state = "open"
                self.state_timer = self.OPEN_DURATION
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
        if self.mirror_state == "mirror":
            effective_speed *= 0.72  # Avanza más firme pero más lento con escudo levantado

        has_los = True if room is None else room.has_line_of_sight(self.center_x, self.center_y, target_x, target_y)
        if room is not None and not has_los:
            wp = room.get_next_path_target(self.center_x, self.center_y, target_x, target_y)
            if wp is not None:
                wdx, wdy = wp[0] - self.center_x, wp[1] - self.center_y
                wdist = math.hypot(wdx, wdy)
                if wdist > 1e-3:
                    self.change_x = (wdx / wdist) * effective_speed
                    self.change_y = (wdy / wdist) * effective_speed
                    self.apply_separation(all_enemies, min_dist=64.0, strength=0.75)
                    return

        vx, vy = self._pick_straight_line_step(dx, dy, effective_speed)
        self.change_x = vx
        self.change_y = vy
        self.apply_separation(all_enemies, min_dist=64.0, strength=0.75)

        if self.mirror_state == "open" and has_los and self.shoot_cooldown <= 0 and enemy_projectiles is not None:
            enemy_projectiles.append(
                EnemyProjectile(
                    self.center_x,
                    self.center_y,
                    target_x,
                    target_y,
                    speed=self.proj_speed * 1.05,
                    damage=self.proj_damage,
                    size=22,
                    kind="mirror",
                )
            )
            self.shoot_cooldown = 2.4
            self.facing_right = dx >= 0
            self.trigger_attack_animation(0.20)

    def draw_telegraph(self):
        if self.mirror_state in ("warn", "mirror"):
            _draw_mirror_shield(self.center_x, self.center_y, active=(self.mirror_state == "mirror"), spin=self._spin)

    def to_net_extra(self) -> dict | None:
        if self.mirror_state not in ("warn", "mirror"):
            return None
        return {"k": "mirror", "act": 1 if self.mirror_state == "mirror" else 0, "sp": round(self._spin, 2)}


def _draw_ash_zone(x: float, y: float, radius: float, is_warn: bool, ratio: float):
    if is_warn:
        prog = 1.0 - max(0.0, min(1.0, ratio))
        arcade.draw_circle_filled(x, y, radius * (0.25 + 0.75 * prog), (255, 130, 42, int(45 + 65 * prog)))
        arcade.draw_circle_outline(x, y, radius, (255, 195, 85, 225), 2.2)
    else:
        fade = min(1.0, max(0.25, ratio * 2.5))
        arcade.draw_circle_filled(x, y, radius, (215, 58, 22, int(125 * fade)))
        arcade.draw_circle_filled(x, y, radius * 0.62, (255, 135, 38, int(145 * fade)))
        arcade.draw_circle_outline(x, y, radius, (255, 210, 95, int(230 * fade)), 2.5)


def _draw_mini_void_well(x: float, y: float, pull_r: float, core_r: float, is_warn: bool, ang: float):
    if is_warn:
        arcade.draw_circle_outline(x, y, pull_r * 0.55, (196, 108, 255, 195), 2.2)
        arcade.draw_circle_filled(x, y, core_r * 0.85, (40, 12, 65, 150))
    else:
        arcade.draw_circle_filled(x, y, pull_r, (96, 30, 148, 34))
        arcade.draw_circle_outline(x, y, pull_r, (196, 108, 255, 130), 1.8)
        arcade.draw_ellipse_outline(x, y, core_r * 3.1, core_r * 1.4, (215, 135, 255, 210), 2.5, tilt_angle=math.degrees(ang))
        arcade.draw_circle_filled(x, y, core_r, (10, 4, 18, 245))
        arcade.draw_circle_outline(x, y, core_r + 1.5, (235, 180, 255, 235), 2.2)


def _draw_mirror_shield(cx: float, cy: float, active: bool, spin: float):
    if not active:
        arcade.draw_circle_outline(cx, cy, 36.0, (245, 175, 255, 175), 2.0)
        return
    arcade.draw_circle_filled(cx, cy, 38.0, (225, 115, 255, 52))
    arcade.draw_circle_outline(cx, cy, 38.0, (255, 235, 255, 245), 3.2)
    # 4 arcos prismáticos giratorios
    for i in range(4):
        a = spin + i * (math.pi / 2.0)
        px = cx + math.cos(a) * 38.0
        py = cy + math.sin(a) * 38.0
        arcade.draw_circle_filled(px, py, 4.5, (255, 255, 255, 245))


def draw_echo_telegraph_from_net(e: dict):
    """Dibuja los telégrafos y zonas de los Mini-Ecos de Jefes en OnlineClientView."""
    tel = e.get("tel")
    if not tel:
        return
    k = tel.get("k")
    if k == "mirage_clone":
        arcade.draw_circle_outline(e["x"], e["y"], 24, (170, 140, 255, 115), 1.5)
    elif k == "ash":
        for z in tel.get("zs", []):
            _draw_ash_zone(z[0], z[1], AshPyromancerEnemy.ZONE_RADIUS, bool(z[2]), float(z[3]))
    elif k == "void":
        _draw_mini_void_well(
            tel["wx"],
            tel["wy"],
            VoidAcolyteEnemy.PULL_RADIUS,
            VoidAcolyteEnemy.CORE_RADIUS,
            is_warn=bool(tel.get("w", 0)),
            ang=float(tel.get("a", 0.0)),
        )
    elif k == "mirror":
        _draw_mirror_shield(e["x"], e["y"], active=bool(tel.get("act", 0)), spin=float(tel.get("sp", 0.0)))
