import math
import random
import arcade
from PIL import Image, ImageDraw
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, TILE_SIZE
from src.entities.enemy import Enemy, EnemyProjectile
from src.entities.enemies.archetypes import (
    _raycast_to_wall,
    _draw_cleave_cone,
    _draw_charge_lane,
    _draw_stun_stars,
)
from src.entities.enemies.echoes import MirageImpEnemy, _draw_ash_zone, _draw_mirror_shield

MINIBOSS_IDS = (
    "centauro",
    "verdugo_solar",
    "relojero_pulsar",
    "tejedora_sombras",
    "solipsia",
)
MINIBOSS_TYPE_SET = set(MINIBOSS_IDS)

MINIBOSS_META: dict[str, dict] = {
    "centauro": {
        "name": "CENTAURO DE LA ESTAMPIDA",
        "subtitle": "Señor de la Carga Imparable",
        "drop_relic": "sombrero_estampida",  # Excepción única: solo suelta el Sombrero (sin cofre)
        "color": (255, 185, 72),
        "hp_base": 540,
    },
    "verdugo_solar": {
        "name": "VERDUGO SOLAR",
        "subtitle": "Hacha de la Supernova",
        "drop_relic": "anillo_ceniza",  # Reliquia Pasiva
        "color": (255, 118, 48),
        "hp_base": 620,
    },
    "relojero_pulsar": {
        "name": "RELOJERO DEL PÚLSAR",
        "subtitle": "Arquitecto del Tic-Tac Eterno",
        "drop_relic": "botas_mercurio",  # Reliquia Pasiva
        "color": (96, 236, 245),
        "hp_base": 560,
    },
    "tejedora_sombras": {
        "name": "TEJEDORA DE SOMBRAS",
        "subtitle": "Hilvanadora del Eclipse",
        "drop_relic": "amuleto_vampirico",  # Reliquia Pasiva
        "color": (215, 155, 255),
        "hp_base": 540,
    },
    "solipsia": {
        "name": "SOLIPSIA, EL ECO SOLITARIO",
        "subtitle": "Mini-Boss Oculto · Caos Prismático",
        "drop_relic": "nucleo_solipsia",  # Reliquia Pasiva única de Solipsia (no se repite en cofres!)
        "color": (255, 224, 96),
        "hp_base": 620,
    },
}

_MB_TEX_CACHE: dict[str, arcade.Texture] = {}


def get_miniboss_texture(mb_id: str) -> arcade.Texture:
    """Sprites grandes y muy reconocibles (96x96) para los 5 Mini-Bosses."""
    if mb_id in _MB_TEX_CACHE:
        return _MB_TEX_CACHE[mb_id]

    img = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    if mb_id == "centauro":
        # Centauro de la Estampida: cuerpo equino, armadura bronce, lanza larga y sombrero mágico con cuernos
        d.ellipse((12, 74, 84, 90), fill=(18, 10, 6, 155))
        # Cuerpo equino y patas
        d.rounded_rectangle((16, 46, 68, 72), radius=12, fill=(134, 72, 40, 255), outline=(52, 26, 14, 255), width=2)
        for lx in (20, 32, 52, 62):
            d.rectangle((lx, 66, lx + 8, 84), fill=(96, 48, 26, 255), outline=(36, 18, 10, 255))
            d.rectangle((lx, 80, lx + 8, 86), fill=(40, 34, 34, 255))
        # Torso guerrero + coraza dorada
        d.rounded_rectangle((36, 22, 66, 52), radius=7, fill=(168, 118, 52, 255), outline=(255, 215, 105, 255), width=2)
        d.rectangle((46, 26, 56, 50), fill=(190, 42, 48, 255))
        # Cabeza + Sombrero Mágico de la Estampida con cuernos dorados
        d.ellipse((40, 12, 62, 30), fill=(210, 160, 120, 255), outline=(72, 44, 28, 255))
        d.ellipse((32, 12, 70, 22), fill=(120, 58, 30, 255), outline=(255, 205, 85, 255), width=2)
        d.polygon([(40, 16), (51, 2), (62, 16)], fill=(152, 72, 36, 255), outline=(255, 215, 95, 255))
        d.polygon([(38, 12), (24, 4), (30, 3), (42, 10)], fill=(252, 240, 208, 255))
        d.polygon([(64, 12), (78, 4), (72, 3), (60, 10)], fill=(252, 240, 208, 255))
        # Lanza larga horizontal con punta brillante
        d.line((28, 38, 92, 34), fill=(185, 138, 72, 255), width=4)
        d.polygon([(82, 28), (95, 34), (82, 41)], fill=(240, 246, 255, 255), outline=(92, 100, 120, 255))
        d.polygon([(70, 36), (80, 36), (76, 48)], fill=(225, 48, 58, 255))

    elif mb_id == "verdugo_solar":
        # Verdugo Solar: armadura obsidiana-fuego, corona solar y gran hacha incandescente
        d.ellipse((14, 76, 82, 91), fill=(28, 10, 6, 160))
        # Aura ardiente
        d.ellipse((16, 14, 80, 78), fill=(255, 96, 30, 58))
        # Piernas y coraza colosal
        d.rounded_rectangle((26, 58, 42, 82), radius=4, fill=(52, 38, 46, 255), outline=(255, 145, 55, 255), width=2)
        d.rounded_rectangle((54, 58, 70, 82), radius=4, fill=(52, 38, 46, 255), outline=(255, 145, 55, 255), width=2)
        d.rounded_rectangle((20, 24, 72, 64), radius=9, fill=(64, 42, 48, 255), outline=(255, 165, 65, 255), width=2)
        d.ellipse((35, 34, 57, 56), fill=(255, 118, 35, 255), outline=(255, 242, 175, 255), width=2)
        # Yelmo con corona solar
        d.rounded_rectangle((32, 10, 60, 30), radius=6, fill=(48, 32, 38, 255), outline=(255, 195, 78, 255), width=2)
        d.rectangle((38, 18, 54, 23), fill=(255, 230, 95, 255))
        for sx in (34, 42, 50, 58):
            d.polygon([(sx - 3, 12), (sx, 2), (sx + 3, 12)], fill=(255, 185, 55, 255))
        # Hacha solar gigantesca a la derecha
        d.line((72, 74, 84, 16), fill=(115, 70, 48, 255), width=5)
        d.polygon([(70, 18), (94, 10), (93, 40), (74, 36)], fill=(255, 130, 38, 255), outline=(255, 248, 195, 255))

    elif mb_id == "relojero_pulsar":
        # Relojero del Púlsar: autómata de bronce con gran reloj de arena cian en el pecho y engranajes
        d.ellipse((18, 76, 78, 90), fill=(10, 24, 34, 155))
        # Engranajes astrales flotantes detrás
        d.ellipse((14, 18, 82, 82), outline=(96, 236, 245, 160), width=3)
        for i in range(8):
            a = i * (math.tau / 8.0)
            gx, gy = 48 + math.cos(a) * 35, 50 + math.sin(a) * 35
            d.ellipse((gx - 5, gy - 5, gx + 5, gy + 5), fill=(215, 175, 88, 235), outline=(96, 236, 245, 255))
        # Chasis de bronce
        d.rounded_rectangle((26, 24, 70, 74), radius=10, fill=(138, 102, 56, 255), outline=(240, 205, 115, 255), width=2)
        # Reloj de arena luminoso en el pecho
        d.polygon([(36, 32), (60, 32), (48, 49)], fill=(96, 236, 245, 245), outline=(235, 255, 255, 255))
        d.polygon([(48, 49), (36, 66), (60, 66)], fill=(45, 175, 215, 245), outline=(235, 255, 255, 255))
        # Cabeza esfera de reloj con manecillas
        d.ellipse((34, 6, 62, 30), fill=(32, 54, 72, 255), outline=(245, 212, 110, 255), width=2)
        d.line((48, 18, 48, 10), fill=(255, 250, 205, 255), width=2)
        d.line((48, 18, 56, 18), fill=(96, 236, 245, 255), width=2)

    elif mb_id == "tejedora_sombras":
        # Tejedora de Sombras: figura espectral índigo con 6 patas/hilos dorados y ojos de eclipse
        d.ellipse((14, 74, 82, 88), fill=(14, 8, 26, 155))
        # 6 hilos/extremidades arácnidas de sombra
        for side in (-1, 1):
            for idx, (oy, tx, ty) in enumerate([(34, 42, 18), (46, 44, 44), (58, 38, 72)]):
                d.line((48 + side * 12, oy, 48 + side * (tx - 6), oy - 8, 48 + side * tx, ty), fill=(195, 155, 255, 235), width=3)
                d.ellipse((48 + side * tx - 3, ty - 3, 48 + side * tx + 3, ty + 3), fill=(236, 194, 82, 255))
        # Manto espectral
        d.polygon([(26, 78), (34, 24), (62, 24), (70, 78), (48, 70)], fill=(48, 28, 86, 255), outline=(225, 175, 255, 255))
        # Cabeza y 4 ojos brillantes de eclipse
        d.ellipse((34, 10, 62, 34), fill=(24, 14, 48, 255), outline=(236, 194, 82, 255), width=2)
        for ex, ey in ((41, 20), (55, 20), (45, 25), (51, 25)):
            d.ellipse((ex - 2.5, ey - 2.5, ex + 2.5, ey + 2.5), fill=(255, 224, 102, 255))

    else:  # solipsia
        # Solipsia, el Eco Solitario: ser radiante dorado-albino con máscara serena, halo y corona solar
        d.ellipse((18, 76, 78, 90), fill=(36, 26, 10, 145))
        # Halo radiante de solipsismo (un universo encerrado en sí mismo)
        d.ellipse((10, 10, 86, 86), fill=(255, 224, 96, 48), outline=(255, 235, 145, 235), width=3)
        d.ellipse((18, 18, 78, 78), outline=(255, 195, 72, 185), width=2)
        # Túnica blanca-dorada levitante
        d.polygon([(28, 76), (36, 30), (60, 30), (68, 76), (48, 70)], fill=(238, 232, 218, 255), outline=(255, 205, 85, 255))
        d.polygon([(40, 72), (44, 34), (52, 34), (56, 72)], fill=(255, 208, 78, 235))
        # Máscara lisa sin rasgos con grieta dorada + corona
        d.ellipse((35, 14, 61, 38), fill=(252, 248, 236, 255), outline=(255, 196, 68, 255), width=2)
        d.line((48, 17, 48, 35), fill=(255, 180, 42, 255), width=2)
        d.polygon([(34, 16), (38, 4), (44, 12), (48, 2), (52, 12), (58, 4), (62, 16)], fill=(255, 215, 72, 255), outline=(255, 250, 220, 255))

    tex = arcade.Texture(name=f"miniboss_tex_{mb_id}", image=img)
    _MB_TEX_CACHE[mb_id] = tex
    return tex


class MiniBossBase(Enemy):
    """Clase base para los 5 Mini-Bosses: barra de vida destacada, resistencia al empuje y drop de Reliquia Única."""

    def __init__(self, x: float, y: float, mb_id: str, stage: int = 1, num_players: int = 1, **kwargs):
        kwargs["enemy_type"] = mb_id
        self._init_kwargs = dict(kwargs)
        super().__init__(x, y, **kwargs)
        self.mb_id = mb_id
        self.stage = stage
        self.meta = MINIBOSS_META[mb_id]
        self.is_miniboss = True
        self.miniboss_name = self.meta["name"]
        self.miniboss_subtitle = self.meta["subtitle"]
        self.miniboss_color = self.meta["color"]
        self.drop_relic_id = self.meta["drop_relic"]

        tex_r = get_miniboss_texture(mb_id)
        tex_l = tex_r.flip_left_right()
        self._anims_right = {"idle": [tex_r], "walk": [tex_r], "attack": [tex_r]}
        self._anims_left = {"idle": [tex_l], "walk": [tex_l], "attack": [tex_l]}
        self.texture = tex_r
        self.display_size = 88
        self._display_size = 88
        self._hitbox_size = 42
        self._base_scale = 88.0 / max(1, tex_r.width)
        self.scale = self._base_scale
        self._apply_consistent_hitbox()

        hp_scale = kwargs.get("hp_scale", 1.0)
        coop = 1.0 + 0.35 * max(0, num_players - 1)
        # Escala robusta: ~540 HP en Stage 1 -> ~2400 HP en Stage 7 (pelea emocionante sin ser eterna)
        stage_mult = 1.0 + 0.42 * max(0, stage - 1)
        self.hp = max(380, int(round(self.meta["hp_base"] * stage_mult * coop)))
        self.max_hp = self.hp
        self.knockback_resistance = 0.15
        self._pending_spawns: list[Enemy] = []

    def pop_pending_spawns(self, room=None) -> list[Enemy]:
        if not self._pending_spawns:
            return []
        out = list(self._pending_spawns)
        self._pending_spawns.clear()
        return out


class CentauroMiniBoss(MiniBossBase):
    """Centauro de la Estampida: colosal (122px), embestidas anchas encadenadas + ondas de choque + aturdimiento en muro."""

    def __init__(self, x: float, y: float, stage: int = 1, num_players: int = 1, **kwargs):
        super().__init__(x, y, "centauro", stage=stage, num_players=num_players, **kwargs)
        # Más grande y con área de impacto mucho más amplia
        self.display_size = 122
        self._display_size = 122
        self._hitbox_size = 62
        self._base_scale = 122.0 / max(1, self.texture.width)
        self.scale = self._base_scale
        self._apply_consistent_hitbox()

        self.speed = round(self.speed * 0.96, 2)
        self.charge_damage = max(30, int(round(self.contact_damage * 1.95)))
        self.charge_hit_radius = 78.0
        self.state = "stalk"  # stalk | telegraph | charging | stunned
        self.state_timer = 0.0
        self.chain_left = 0
        self.charge_cooldown = 1.0
        self.charge_dx, self.charge_dy = 1.0, 0.0
        self.lane_end = (x, y)
        self._hit_ids: set[int] = set()
        self._stun_spin = 0.0

    def update_status(self, delta_time: float) -> bool:
        if self.charge_cooldown > 0:
            self.charge_cooldown = max(0.0, self.charge_cooldown - delta_time)
        if self.state_timer > 0:
            self.state_timer = max(0.0, self.state_timer - delta_time)
        if self.state == "stunned":
            self._stun_spin += delta_time * 6.5
            self.damage_taken_mult = 1.4
        else:
            self.damage_taken_mult = 1.0
        return super().update_status(delta_time)

    def _begin_charge_telegraph(self, target_x: float, target_y: float, room):
        dx = target_x - self.center_x
        dy = target_y - self.center_y
        dist = max(1e-4, math.hypot(dx, dy))
        self.charge_dx, self.charge_dy = dx / dist, dy / dist
        self.facing_right = self.charge_dx >= 0
        self.lane_end = _raycast_to_wall(self.center_x, self.center_y, self.charge_dx, self.charge_dy, room, max_dist=650.0)
        self.state = "telegraph"
        self.state_timer = 0.56
        self.change_x = self.change_y = 0

    def chase_or_tactics(
        self, target_x, target_y, wall_list, enemy_projectiles=None, room=None,
        spell_list=None, delta_time=1/60, players=None, vfx=None, damage_callback=None, all_enemies=None,
    ):
        if self.state == "stunned":
            self.change_x = self.change_y = 0
            if self.state_timer <= 0:
                self.state = "stalk"
                self.charge_cooldown = 1.6
            return

        if self.state == "telegraph":
            self.change_x = self.change_y = 0
            if self.state_timer <= 0:
                self.state = "charging"
                self.state_timer = 0.85
                self._hit_ids.clear()
                if vfx:
                    vfx.burst(self.center_x, self.center_y, (255, 185, 72), count=10, speed=140, size=10)
            return

        if self.state == "charging":
            spd = min(11.8, max(7.2, self.speed * 3.8))
            self.change_x = self.charge_dx * spd
            self.change_y = self.charge_dy * spd
            self.facing_right = self.charge_dx >= 0

            if players is not None and damage_callback is not None:
                for p in players:
                    if p.is_alive and p.player_id not in self._hit_ids:
                        if math.hypot(p.center_x - self.center_x, p.center_y - self.center_y) < self.charge_hit_radius:
                            self._hit_ids.add(p.player_id)
                            damage_callback(p, self.charge_damage, burst_color=(255, 165, 50), shake=8.5)

            probe_x = self.center_x + self.charge_dx * (spd + 28.0)
            probe_y = self.center_y + self.charge_dy * (spd + 28.0)
            max_w = getattr(room, "pixel_width", SCREEN_WIDTH) if room else SCREEN_WIDTH
            max_h = getattr(room, "pixel_height", SCREEN_HEIGHT) if room else SCREEN_HEIGHT
            hit_wall = (
                probe_x < TILE_SIZE * 1.4 or probe_x > max_w - TILE_SIZE * 1.4
                or probe_y < TILE_SIZE * 1.4 or probe_y > max_h - TILE_SIZE * 1.4
                or (room is not None and room._to_cell(probe_x, probe_y) in room.blocked_cells)
            )
            if hit_wall or self.state_timer <= 0:
                # Onda de impacto de área amplia (96px) + 8 fragmentos radiales de piedra al frenar/chocar
                if players is not None and damage_callback is not None:
                    for p in players:
                        if p.is_alive and p.player_id not in self._hit_ids:
                            if math.hypot(p.center_x - self.center_x, p.center_y - self.center_y) <= 96.0:
                                self._hit_ids.add(p.player_id)
                                damage_callback(p, max(20, int(self.charge_damage * 0.78)), burst_color=(255, 185, 72), shake=7.5)
                if enemy_projectiles is not None:
                    for i in range(8):
                        a = i * (math.tau / 8.0)
                        enemy_projectiles.append(
                            EnemyProjectile(
                                self.center_x, self.center_y,
                                self.center_x + math.cos(a) * 160, self.center_y + math.sin(a) * 160,
                                speed=max(3.8, self.proj_speed * 1.0), damage=self.proj_damage, size=24, kind="mage",
                            )
                        )
                if vfx:
                    vfx.add_shake(6.0, 0.22)
                self.chain_left -= 1
                if self.chain_left > 0:
                    self._begin_charge_telegraph(target_x, target_y, room)
                elif hit_wall:
                    self.state = "stunned"
                    self.state_timer = 1.25
                    self.change_x = self.change_y = 0
                    if vfx:
                        vfx.spawn_text("¡ATURDIDO! x1.4", self.center_x, self.top + 16, arcade.color.GOLD, 12, lifetime=1.1)
                else:
                    self.state = "stalk"
                    self.charge_cooldown = 1.75
            return

        # Modo stalk
        dx, dy = target_x - self.center_x, target_y - self.center_y
        dist = max(1e-4, math.hypot(dx, dy))
        if self.charge_cooldown <= 0:
            self.chain_left = 3 if self.hp < self.max_hp * 0.55 else 2
            self._begin_charge_telegraph(target_x, target_y, room)
            return

        vx, vy = self._pick_straight_line_step(dx, dy, self.speed)
        self.change_x, self.change_y = vx, vy

    def draw_telegraph(self):
        if self.state == "telegraph":
            _draw_wide_charge_lane(self.center_x, self.center_y, self.lane_end[0], self.lane_end[1], half_w=46.0)
        elif self.state == "charging":
            arcade.draw_circle_filled(self.center_x, self.center_y, self.charge_hit_radius, (255, 165, 45, 52))
            arcade.draw_circle_outline(self.center_x, self.center_y, self.charge_hit_radius, (255, 215, 95, 225), 3.0)
        elif self.state == "stunned":
            _draw_stun_stars(self.center_x, self.top + 18, self._stun_spin)

    def to_net_extra(self) -> dict | None:
        if self.state == "telegraph":
            return {"k": "wcharge", "ex": round(self.lane_end[0], 1), "ey": round(self.lane_end[1], 1), "hw": 46.0}
        if self.state == "charging":
            return {"k": "caura", "r": self.charge_hit_radius}
        if self.state == "stunned":
            return {"k": "stun", "sp": round(self._stun_spin, 2)}
        return None


class SolipsiaMiniBoss(MiniBossBase):
    """Solipsia, el Eco Solitario (Stage 5): rebota veloz por toda la sala, escudo repelente periódico y caos multidireccional."""

    OPEN_DUR = 3.1
    WARN_DUR = 0.50
    REPEL_DUR = 2.45

    def __init__(self, x: float, y: float, stage: int = 1, num_players: int = 1, **kwargs):
        super().__init__(x, y, "solipsia", stage=stage, num_players=num_players, **kwargs)
        # Muy rápida rebotando por todo el salón + daño de contacto alto
        self.speed = min(6.2, max(4.6, round(self.speed * 1.95, 2)))
        self.contact_damage = max(24, int(round(self.contact_damage * 1.35)))
        ang = random.choice((0.62, 2.52, 3.76, 5.66))
        self.bounce_vx = math.cos(ang) * self.speed
        self.bounce_vy = math.sin(ang) * self.speed
        self._prev_x, self._prev_y = x, y
        self._bounces = 0

        self.orbit_angle = 0.0
        self.orbit_phase = 0.0
        self.orbit_radius = 120.0
        self.chaos_cooldown = 1.05
        self._orb_hit_cd: dict[int, float] = {}

        # Escudo repelente periódico: refleja proyectiles y bloquea ataques mientras está activo
        self.mirror_state = "open"  # open | warn | mirror
        self.mirror_timer = 2.6
        self._shield_spin = 0.0

    @property
    def is_reflecting_spells(self) -> bool:
        return self.mirror_state == "mirror"

    def apply_element_hit(self, element: str, damage: int) -> bool:
        if self.mirror_state == "mirror":
            self.last_damage_taken = 0
            self.last_reaction_triggered = "¡REPELIDO!"
            return False
        return super().apply_element_hit(element, damage)

    def get_solar_orb_positions(self) -> list[tuple[float, float]]:
        return [
            (
                self.center_x + math.cos(self.orbit_angle + i * (math.tau / 3.0)) * self.orbit_radius,
                self.center_y + math.sin(self.orbit_angle + i * (math.tau / 3.0)) * self.orbit_radius,
            )
            for i in range(3)
        ]

    def update_status(self, delta_time: float) -> bool:
        self.orbit_angle = (self.orbit_angle + delta_time * 3.1) % math.tau
        self.orbit_phase += delta_time * 1.9
        self.orbit_radius = 128.0 + math.sin(self.orbit_phase) * 58.0
        self._shield_spin += delta_time * 4.5
        if self.chaos_cooldown > 0:
            self.chaos_cooldown = max(0.0, self.chaos_cooldown - delta_time)

        self.mirror_timer -= delta_time
        if self.mirror_timer <= 0:
            if self.mirror_state == "open":
                self.mirror_state = "warn"
                self.mirror_timer = self.WARN_DUR
            elif self.mirror_state == "warn":
                self.mirror_state = "mirror"
                self.mirror_timer = self.REPEL_DUR
            else:
                self.mirror_state = "open"
                self.mirror_timer = self.OPEN_DUR

        for pid in list(self._orb_hit_cd.keys()):
            self._orb_hit_cd[pid] -= delta_time
            if self._orb_hit_cd[pid] <= 0:
                del self._orb_hit_cd[pid]
        return super().update_status(delta_time)

    def chase_or_tactics(
        self, target_x, target_y, wall_list, enemy_projectiles=None, room=None,
        spell_list=None, delta_time=1/60, players=None, vfx=None, damage_callback=None, all_enemies=None,
    ):
        # Daño de los 3 orbes orbitantes
        if players is not None and damage_callback is not None:
            for ox, oy in self.get_solar_orb_positions():
                for p in players:
                    if p.is_alive and p.player_id not in self._orb_hit_cd:
                        if math.hypot(p.center_x - ox, p.center_y - oy) < 30.0:
                            self._orb_hit_cd[p.player_id] = 0.60
                            damage_callback(p, self.proj_damage, burst_color=(255, 224, 96), shake=4.5)

        # Movimiento de rebote veloz por toda la sala contra paredes y pilares!
        moved_x = self.center_x - self._prev_x
        moved_y = self.center_y - self._prev_y
        self._prev_x, self._prev_y = self.center_x, self.center_y

        max_w = getattr(room, "pixel_width", SCREEN_WIDTH) if room else SCREEN_WIDTH
        max_h = getattr(room, "pixel_height", SCREEN_HEIGHT) if room else SCREEN_HEIGHT
        margin = TILE_SIZE + 34.0
        bounced = False

        nx = self.center_x + self.bounce_vx * 2.2
        if (
            (abs(self.bounce_vx) > 0.4 and abs(moved_x) < abs(self.bounce_vx) * 0.25)
            or nx < margin or nx > max_w - margin
            or (room is not None and room._to_cell(nx, self.center_y) in room.blocked_cells)
        ):
            self.bounce_vx = -self.bounce_vx
            bounced = True

        ny = self.center_y + self.bounce_vy * 2.2
        if (
            (abs(self.bounce_vy) > 0.4 and abs(moved_y) < abs(self.bounce_vy) * 0.25)
            or ny < margin or ny > max_h - margin
            or (room is not None and room._to_cell(self.center_x, ny) in room.blocked_cells)
        ):
            self.bounce_vy = -self.bounce_vy
            bounced = True

        if bounced:
            self._bounces += 1
            if self._bounces % 2 == 0:
                pdx, pdy = target_x - self.center_x, target_y - self.center_y
                pdist = max(1e-4, math.hypot(pdx, pdy))
                cur = max(1e-4, math.hypot(self.bounce_vx, self.bounce_vy))
                bx = (self.bounce_vx / cur) * 0.68 + (pdx / pdist) * 0.32
                by = (self.bounce_vy / cur) * 0.68 + (pdy / pdist) * 0.32
                blen = max(1e-4, math.hypot(bx, by))
                self.bounce_vx = (bx / blen) * self.speed
                self.bounce_vy = (by / blen) * self.speed
            if vfx:
                vfx.burst(self.center_x, self.center_y, (255, 224, 96), count=6, speed=110, size=8, lifetime=0.22)

        cur_len = max(1e-4, math.hypot(self.bounce_vx, self.bounce_vy))
        cur_spd = self.speed * (1.15 if self.hp < self.max_hp * 0.5 else 1.0)
        self.change_x = (self.bounce_vx / cur_len) * cur_spd
        self.change_y = (self.bounce_vy / cur_len) * cur_spd
        self.facing_right = self.change_x >= 0

        # Caos de proyectiles en muchas direcciones (espiral + abanico aleatorio multidireccional)
        ratio = self.hp / max(1, self.max_hp)
        if self.chaos_cooldown <= 0 and enemy_projectiles is not None:
            self.chaos_cooldown = 1.25 if ratio > 0.5 else 0.92
            ring_count = 10 if ratio > 0.5 else 14
            for i in range(ring_count):
                a = self.orbit_angle + i * (math.tau / ring_count) + random.uniform(-0.14, 0.14)
                kind = "mirror" if (i % 2 == 0) else "arcane"
                spd_j = random.uniform(0.92, 1.22)
                enemy_projectiles.append(
                    EnemyProjectile(
                        self.center_x, self.center_y,
                        self.center_x + math.cos(a) * 180, self.center_y + math.sin(a) * 180,
                        speed=max(4.0, self.proj_speed * spd_j), damage=self.proj_damage, size=22, kind=kind,
                    )
                )

    def draw_telegraph(self):
        arcade.draw_circle_outline(self.center_x, self.center_y, self.orbit_radius, (255, 224, 96, 90), 1.8)
        for ox, oy in self.get_solar_orb_positions():
            arcade.draw_circle_filled(ox, oy, 14.0, (255, 185, 45, 195))
            arcade.draw_circle_filled(ox, oy, 8.0, (255, 252, 210, 255))
            arcade.draw_circle_outline(ox, oy, 15.0, (255, 235, 145, 240), 2.0)
        if self.mirror_state in ("warn", "mirror"):
            _draw_mirror_shield(self.center_x, self.center_y, active=(self.mirror_state == "mirror"), spin=self._shield_spin)

    def to_net_extra(self) -> dict | None:
        return {
            "k": "solipsia",
            "r": round(self.orbit_radius, 1),
            "os": [[round(ox, 1), round(oy, 1)] for ox, oy in self.get_solar_orb_positions()],
            "ms": 2 if self.mirror_state == "mirror" else (1 if self.mirror_state == "warn" else 0),
            "sp": round(self._shield_spin, 2),
        }


class VerdugoSolarMiniBoss(MiniBossBase):
    """Verdugo Solar (Stage 2): veloz e implacable, tajo colosal de 195px + ondas de fuego + erupciones solares."""

    def __init__(self, x: float, y: float, stage: int = 1, num_players: int = 1, **kwargs):
        super().__init__(x, y, "verdugo_solar", stage=stage, num_players=num_players, **kwargs)
        # Mucho más rápido para que se sienta verdaderamente peligroso!
        self.speed = min(4.8, max(3.2, round(self.speed * 1.38, 2)))
        self.cleave_radius = 195.0
        self.cleave_half_arc = math.radians(80.0)
        self.cleave_damage = max(32, int(round(self.contact_damage * 1.9)))
        self.state = "chase"
        self.state_timer = 0.0
        self.swing_cooldown = 0.85
        self.eruption_cooldown = 2.6
        self.swing_angle = 0.0
        self._cleave_done = False
        self.eruptions: list[dict] = []

    def update_status(self, delta_time: float) -> bool:
        if self.swing_cooldown > 0:
            self.swing_cooldown = max(0.0, self.swing_cooldown - delta_time)
        if self.eruption_cooldown > 0:
            self.eruption_cooldown = max(0.0, self.eruption_cooldown - delta_time)
        if self.state_timer > 0:
            self.state_timer = max(0.0, self.state_timer - delta_time)
        alive = []
        for z in self.eruptions:
            if z["warn"] > 0:
                z["warn"] = max(0.0, z["warn"] - delta_time)
                alive.append(z)
            else:
                z["dur"] -= delta_time
                z["tick"] = max(0.0, z["tick"] - delta_time)
                if z["dur"] > 0:
                    alive.append(z)
        self.eruptions = alive
        return super().update_status(delta_time)

    def chase_or_tactics(
        self, target_x, target_y, wall_list, enemy_projectiles=None, room=None,
        spell_list=None, delta_time=1/60, players=None, vfx=None, damage_callback=None, all_enemies=None,
    ):
        # Daño de erupciones solares
        if players is not None and damage_callback is not None:
            for z in self.eruptions:
                if z["warn"] <= 0 and z["tick"] <= 0:
                    for p in players:
                        if p.is_alive and math.hypot(p.center_x - z["x"], p.center_y - z["y"]) <= 62.0:
                            damage_callback(p, max(16, int(self.contact_damage)), burst_color=(255, 110, 35), shake=5.0)
                            z["tick"] = 0.65

        if self.eruption_cooldown <= 0 and players:
            self.eruption_cooldown = 3.45
            for p in players:
                if p.is_alive:
                    self.eruptions.append({"x": p.center_x, "y": p.center_y, "warn": 0.85, "dur": 2.4, "tick": 0.0})
                    for off_a in (0.0, 2.1, 4.2):
                        ex = p.center_x + math.cos(off_a) * 110
                        ey = p.center_y + math.sin(off_a) * 110
                        self.eruptions.append({"x": ex, "y": ey, "warn": 0.95, "dur": 2.2, "tick": 0.0})

        dx, dy = target_x - self.center_x, target_y - self.center_y
        dist = math.hypot(dx, dy)

        if self.state == "windup":
            self.change_x = self.change_y = 0
            if self.state_timer <= 0:
                self.state = "swing"
                self.state_timer = 0.25
                self._cleave_done = False
                if vfx:
                    vfx.add_shake(6.5, 0.22)
                if enemy_projectiles is not None:
                    for off in (-0.38, 0.0, 0.38):
                        a = self.swing_angle + off
                        enemy_projectiles.append(
                            EnemyProjectile(
                                self.center_x, self.center_y,
                                self.center_x + math.cos(a) * 180, self.center_y + math.sin(a) * 180,
                                speed=max(4.4, self.proj_speed * 1.15), damage=self.proj_damage, size=28, kind="mage",
                            )
                        )
            return

        if self.state == "swing":
            self.change_x = self.change_y = 0
            if not self._cleave_done and players is not None and damage_callback is not None:
                self._cleave_done = True
                for p in players:
                    if not p.is_alive:
                        continue
                    pdx, pdy = p.center_x - self.center_x, p.center_y - self.center_y
                    if math.hypot(pdx, pdy) <= self.cleave_radius:
                        diff = abs((math.atan2(pdy, pdx) - self.swing_angle + math.pi) % math.tau - math.pi)
                        if diff <= self.cleave_half_arc:
                            damage_callback(p, self.cleave_damage, burst_color=(255, 90, 35), shake=8.5)
            if self.state_timer <= 0:
                self.state = "chase"
                self.swing_cooldown = 1.05
            return

        if dist < 180.0 and self.swing_cooldown <= 0:
            self.state = "windup"
            self.state_timer = 0.56
            self.swing_angle = math.atan2(dy, dx)
            self.facing_right = dx >= 0
            self.change_x = self.change_y = 0
            return

        vx, vy = self._pick_straight_line_step(dx, dy, self.speed)
        self.change_x, self.change_y = vx, vy

    def draw_telegraph(self):
        for z in self.eruptions:
            _draw_ash_zone(z["x"], z["y"], 62.0, z["warn"] > 0, z["warn"] / 0.9 if z["warn"] > 0 else z["dur"] / 2.4)
        if self.state in ("windup", "swing"):
            prog = 1.0 - (self.state_timer / 0.68) if self.state == "windup" else 1.0
            _draw_cleave_cone(self.center_x, self.center_y, self.swing_angle, self.cleave_radius, self.cleave_half_arc, self.state == "swing", max(0.0, min(1.0, prog)))

    def to_net_extra(self) -> dict | None:
        if self.state in ("windup", "swing"):
            prog = 1.0 - (self.state_timer / 0.68) if self.state == "windup" else 1.0
            return {"k": "cleave", "a": round(self.swing_angle, 3), "r": self.cleave_radius, "ha": round(self.cleave_half_arc, 3), "sw": self.state == "swing", "p": round(max(0.0, min(1.0, prog)), 2)}
        if self.eruptions:
            return {"k": "ash", "zs": [[round(z["x"], 1), round(z["y"], 1), 1 if z["warn"] > 0 else 0, round(z["warn"] / 0.9 if z["warn"] > 0 else z["dur"] / 2.4, 2)] for z in self.eruptions]}
        return None


class TejedoraSombrasMiniBoss(MiniBossBase):
    """Tejedora de Sombras: teletransporte con bombas sombrías + invoca Diablillos de Espejismo + abanicos de 5 orbes."""

    def __init__(self, x: float, y: float, stage: int = 1, num_players: int = 1, **kwargs):
        super().__init__(x, y, "tejedora_sombras", stage=stage, num_players=num_players, **kwargs)
        self.speed = round(self.speed * 1.05, 2)
        self.blink_cooldown = 2.8
        self.fan_cooldown = 1.6
        self.summon_cooldown = 4.5
        self.shadow_bombs: list[dict] = []

    def update_status(self, delta_time: float) -> bool:
        if self.blink_cooldown > 0:
            self.blink_cooldown = max(0.0, self.blink_cooldown - delta_time)
        if self.fan_cooldown > 0:
            self.fan_cooldown = max(0.0, self.fan_cooldown - delta_time)
        if self.summon_cooldown > 0:
            self.summon_cooldown = max(0.0, self.summon_cooldown - delta_time)
        return super().update_status(delta_time)

    def chase_or_tactics(
        self, target_x, target_y, wall_list, enemy_projectiles=None, room=None,
        spell_list=None, delta_time=1/60, players=None, vfx=None, damage_callback=None, all_enemies=None,
    ):
        # Actualizar bombas de sombra
        alive_bombs = []
        for b in self.shadow_bombs:
            b["t"] -= delta_time
            if b["t"] <= 0:
                if vfx:
                    vfx.ring_burst(b["x"], b["y"], (215, 135, 255), count=14, speed=165, size=11)
                if players is not None and damage_callback is not None:
                    for p in players:
                        if p.is_alive and math.hypot(p.center_x - b["x"], p.center_y - b["y"]) <= 88.0:
                            damage_callback(p, max(20, int(self.proj_damage * 1.25)), burst_color=(195, 115, 255), shake=5.5)
            else:
                alive_bombs.append(b)
        self.shadow_bombs = alive_bombs

        # Teletransporte dejando trampa de sombra atrás + corona de 8 proyectiles al llegar!
        if self.blink_cooldown <= 0 and room is not None:
            self.blink_cooldown = 3.35
            self.shadow_bombs.append({"x": self.center_x, "y": self.center_y, "t": 0.90})
            for _ in range(15):
                col = random.randint(3, room.grid_cols - 4)
                row = random.randint(3, room.grid_rows - 4)
                if (col, row) not in room.blocked_cells:
                    nx, ny = col * TILE_SIZE + TILE_SIZE / 2, row * TILE_SIZE + TILE_SIZE / 2
                    if math.hypot(nx - target_x, ny - target_y) >= 180.0:
                        self.center_x, self.center_y = nx, ny
                        if vfx:
                            vfx.ring_burst(nx, ny, (236, 194, 82), count=14, speed=140, size=10)
                        if enemy_projectiles is not None:
                            for i in range(8):
                                a = i * (math.tau / 8.0)
                                enemy_projectiles.append(
                                    EnemyProjectile(
                                        nx, ny, nx + math.cos(a) * 180, ny + math.sin(a) * 180,
                                        speed=max(4.0, self.proj_speed * 1.05), damage=self.proj_damage, size=22, kind="mirror",
                                    )
                                )
                        break

        # Invocar hasta 2 Diablillos de Espejismo de apoyo
        if self.summon_cooldown <= 0:
            self.summon_cooldown = 7.0
            cur_imps = sum(1 for e in (all_enemies or []) if e.enemy_type == "mirage_imp")
            if cur_imps < 2:
                imp = MirageImpEnemy(self.center_x + random.choice((-45, 45)), self.center_y, **self._init_kwargs)
                self._pending_spawns.append(imp)

        # Abanico denso de 9 orbes sombríos
        dx, dy = target_x - self.center_x, target_y - self.center_y
        if self.fan_cooldown <= 0 and enemy_projectiles is not None:
            self.fan_cooldown = 1.55
            base = math.atan2(dy, dx)
            for off in (-0.72, -0.54, -0.36, -0.18, 0.0, 0.18, 0.36, 0.54, 0.72):
                a = base + off
                enemy_projectiles.append(
                    EnemyProjectile(
                        self.center_x, self.center_y,
                        self.center_x + math.cos(a) * 180, self.center_y + math.sin(a) * 180,
                        speed=max(4.1, self.proj_speed * 1.05), damage=self.proj_damage, size=22, kind="mirror",
                    )
                )

        vx, vy = self._pick_diagonal_step(dx, dy, room, evade=(math.hypot(dx, dy) < 230.0))
        self.change_x = vx * self.speed
        self.change_y = vy * self.speed

    def draw_telegraph(self):
        for b in self.shadow_bombs:
            prog = 1.0 - max(0.0, b["t"] / 0.95)
            arcade.draw_circle_filled(b["x"], b["y"], 88.0 * (0.25 + 0.75 * prog), (165, 80, 235, int(60 + 85 * prog)))
            arcade.draw_circle_outline(b["x"], b["y"], 88.0, (236, 194, 82, 230), 2.5)

    def to_net_extra(self) -> dict | None:
        if not self.shadow_bombs:
            return None
        return {"k": "sbomb", "bs": [[round(b["x"], 1), round(b["y"], 1), round(1.0 - b["t"] / 0.95, 2)] for b in self.shadow_bombs]}


class RelojeroPulsarMiniBoss(MiniBossBase):
    """Relojero del Púlsar: manecillas rotatorias de 4/8 rayos + pulso temporal cian."""

    def __init__(self, x: float, y: float, stage: int = 1, num_players: int = 1, **kwargs):
        super().__init__(x, y, "relojero_pulsar", stage=stage, num_players=num_players, **kwargs)
        self.speed = round(self.speed * 0.85, 2)
        self.clock_angle = 0.0
        self.tick_cooldown = 1.25
        self.tick_count = 0
        self.pulse_ring_r = 0.0
        self.pulse_active = False

    def update_status(self, delta_time: float) -> bool:
        self.clock_angle = (self.clock_angle + delta_time * 1.15) % math.tau
        if self.tick_cooldown > 0:
            self.tick_cooldown = max(0.0, self.tick_cooldown - delta_time)
        if self.pulse_active:
            self.pulse_ring_r += delta_time * 320.0
            if self.pulse_ring_r > 240.0:
                self.pulse_active = False
        return super().update_status(delta_time)

    def chase_or_tactics(
        self, target_x, target_y, wall_list, enemy_projectiles=None, room=None,
        spell_list=None, delta_time=1/60, players=None, vfx=None, damage_callback=None, all_enemies=None,
    ):
        if self.tick_cooldown <= 0 and enemy_projectiles is not None:
            self.tick_count += 1
            fast_phase = self.hp < self.max_hp * 0.5
            self.tick_cooldown = 0.88 if fast_phase else 1.12
            if fast_phase:
                arms = 16 if (self.tick_count % 2 == 0) else 12
            else:
                arms = 12 if (self.tick_count % 2 == 0) else 8
            for i in range(arms):
                a = self.clock_angle + i * (math.tau / arms)
                enemy_projectiles.append(
                    EnemyProjectile(
                        self.center_x, self.center_y,
                        self.center_x + math.cos(a) * 180, self.center_y + math.sin(a) * 180,
                        speed=max(4.2, self.proj_speed * (1.22 if fast_phase else 1.08)),
                        damage=self.proj_damage,
                        size=24,
                        kind="arcane",
                    )
                )
            # Además lanza 2–3 disparos dirigidos al jugador en cada tic-tac
            aim_base = math.atan2(target_y - self.center_y, target_x - self.center_x)
            aim_offs = (-0.22, 0.0, 0.22) if fast_phase else (-0.16, 0.16)
            for off in aim_offs:
                a = aim_base + off
                enemy_projectiles.append(
                    EnemyProjectile(
                        self.center_x, self.center_y,
                        self.center_x + math.cos(a) * 180, self.center_y + math.sin(a) * 180,
                        speed=max(4.6, self.proj_speed * 1.25),
                        damage=self.proj_damage,
                        size=22,
                        kind="mage",
                    )
                )
            if self.tick_count % 2 == 0:
                self.pulse_active = True
                self.pulse_ring_r = 35.0
                if vfx:
                    vfx.ring_burst(self.center_x, self.center_y, (96, 236, 245), count=16, speed=175, size=11)

        dx, dy = target_x - self.center_x, target_y - self.center_y
        vx, vy = self._pick_diagonal_step(dx, dy, room, evade=(math.hypot(dx, dy) < 210.0))
        self.change_x = vx * self.speed
        self.change_y = vy * self.speed

    def draw_telegraph(self):
        # Esfera de reloj tenue alrededor del Relojero
        arcade.draw_circle_outline(self.center_x, self.center_y, 62.0, (96, 236, 245, 110), 1.8)
        hx = self.center_x + math.cos(self.clock_angle) * 62.0
        hy = self.center_y + math.sin(self.clock_angle) * 62.0
        arcade.draw_line(self.center_x, self.center_y, hx, hy, (96, 236, 245, 185), 2.2)
        if self.pulse_active:
            arcade.draw_circle_outline(self.center_x, self.center_y, self.pulse_ring_r, (96, 236, 245, 180), 3.0)

    def to_net_extra(self) -> dict | None:
        return {"k": "clock", "a": round(self.clock_angle, 2), "pr": round(self.pulse_ring_r, 1) if self.pulse_active else 0}


def _draw_wide_charge_lane(x1: float, y1: float, x2: float, y2: float, half_w: float = 46.0):
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / dist * half_w, dx / dist * half_w
    quad = [(x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x2 - nx, y2 - ny), (x2 + nx, y2 + ny)]
    arcade.draw_polygon_filled(quad, (255, 145, 35, 72))
    arcade.draw_line(x1 + nx, y1 + ny, x2 + nx, y2 + ny, (255, 205, 85, 235), 2.8)
    arcade.draw_line(x1 - nx, y1 - ny, x2 - nx, y2 - ny, (255, 205, 85, 235), 2.8)
    arcade.draw_line(x1, y1, x2, y2, (255, 245, 185, 210), 2.4)


def draw_miniboss_telegraph_from_net(e: dict):
    """Dibuja telégrafos exclusivos de Mini-Bosses en OnlineClientView."""
    tel = e.get("tel")
    if not tel:
        return
    k = tel.get("k")
    if k == "wcharge":
        _draw_wide_charge_lane(e["x"], e["y"], tel["ex"], tel["ey"], half_w=float(tel.get("hw", 46.0)))
    elif k == "caura":
        rad = float(tel.get("r", 78.0))
        arcade.draw_circle_filled(e["x"], e["y"], rad, (255, 165, 45, 52))
        arcade.draw_circle_outline(e["x"], e["y"], rad, (255, 215, 95, 225), 3.0)
    elif k == "solipsia":
        arcade.draw_circle_outline(e["x"], e["y"], float(tel.get("r", 115.0)), (255, 224, 96, 85), 1.6)
        for ox, oy in tel.get("os", []):
            arcade.draw_circle_filled(ox, oy, 14.0, (255, 185, 45, 195))
            arcade.draw_circle_filled(ox, oy, 8.0, (255, 252, 210, 255))
        ms = int(tel.get("ms", 0))
        if ms > 0:
            _draw_mirror_shield(e["x"], e["y"], active=(ms >= 2), spin=float(tel.get("sp", 0.0)))
    elif k == "sbomb":
        for bx, by, prog in tel.get("bs", []):
            arcade.draw_circle_filled(bx, by, 88.0 * (0.25 + 0.75 * prog), (165, 80, 235, int(60 + 85 * prog)))
            arcade.draw_circle_outline(bx, by, 88.0, (236, 194, 82, 230), 2.5)
    elif k == "clock":
        ang = float(tel.get("a", 0.0))
        arcade.draw_circle_outline(e["x"], e["y"], 62.0, (96, 236, 245, 110), 1.8)
        arcade.draw_line(e["x"], e["y"], e["x"] + math.cos(ang) * 62.0, e["y"] + math.sin(ang) * 62.0, (96, 236, 245, 185), 2.2)
        pr = float(tel.get("pr", 0))
        if pr > 0:
            arcade.draw_circle_outline(e["x"], e["y"], pr, (96, 236, 245, 180), 3.0)


def create_miniboss(x: float, y: float, mb_id: str, stage: int = 1, num_players: int = 1, **kwargs) -> MiniBossBase:
    if mb_id == "centauro":
        return CentauroMiniBoss(x, y, stage=stage, num_players=num_players, **kwargs)
    if mb_id == "verdugo_solar":
        return VerdugoSolarMiniBoss(x, y, stage=stage, num_players=num_players, **kwargs)
    if mb_id == "relojero_pulsar":
        return RelojeroPulsarMiniBoss(x, y, stage=stage, num_players=num_players, **kwargs)
    if mb_id == "tejedora_sombras":
        return TejedoraSombrasMiniBoss(x, y, stage=stage, num_players=num_players, **kwargs)
    return SolipsiaMiniBoss(x, y, stage=stage, num_players=num_players, **kwargs)
