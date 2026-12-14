import math
import random
import arcade
from PIL import Image, ImageDraw
from src.controls import controls

RELIC_CATALOG: dict[str, dict] = {
    # ==================== 5 RELIQUIAS ACTIVAS (Tecla F por defecto) ====================
    "sombrero_estampida": {
        "id": "sombrero_estampida",
        "name": "Sombrero de la Estampida",
        "short": "Estampida",
        "kind": "active",
        "cooldown": 4.0,
        "color": (255, 185, 72),
        "desc": "Dash de embestida imparable que arrolla y empuja enemigos.",
    },
    "reloj_arena_aion": {
        "id": "reloj_arena_aion",
        "name": "Reloj de Arena de Aión",
        "short": "Reloj Aión",
        "kind": "active",
        "cooldown": 9.0,
        "color": (96, 236, 245),
        "desc": "Ralentiza enemigos y proyectiles al 38% durante 3.5s.",
    },
    "espejo_aporia": {
        "id": "espejo_aporia",
        "name": "Espejo de Aporía",
        "short": "Espejo",
        "kind": "active",
        "cooldown": 6.5,
        "color": (235, 138, 255),
        "desc": "Escudo espejo (2.8s): bloquea golpes y refleja proyectiles x2.5 daño.",
    },
    "capa_eclipse": {
        "id": "capa_eclipse",
        "name": "Capa del Eclipse",
        "short": "Eclipse",
        "kind": "active",
        "cooldown": 5.5,
        "color": (236, 194, 82),
        "desc": "Teletransporte sombrío + deja un clon explosivo atrás.",
    },
    "grimoire_nova": {
        "id": "grimoire_nova",
        "name": "Grimorio de la Nova",
        "short": "Supernova",
        "kind": "active",
        "cooldown": 7.0,
        "color": (255, 118, 48),
        "desc": "Gran explosión estelar AoE (x3.2 daño) + 12 llamas ardientes.",
    },

    # ==================== 5 RELIQUIAS PASIVAS (Acumulables) ====================
    "corona_orbita": {
        "id": "corona_orbita",
        "name": "Corona de Órbita",
        "short": "Órbita",
        "kind": "passive",
        "cooldown": 0.0,
        "color": (255, 224, 96),
        "desc": "Pasiva: 2 orbes solares orbitan alrededor tuyo dañando enemigos.",
    },
    "botas_mercurio": {
        "id": "botas_mercurio",
        "name": "Botas de Mercurio",
        "short": "Mercurio",
        "kind": "passive",
        "cooldown": 0.0,
        "color": (120, 235, 255),
        "desc": "Pasiva: +1.1 velocidad y -18% enfriamiento de Reliquia Activa.",
        "miniboss_drop": True,
    },
    "lente_cuasar": {
        "id": "lente_cuasar",
        "name": "Lente del Cuásar",
        "short": "Crítico",
        "kind": "passive",
        "cooldown": 0.0,
        "color": (255, 215, 75),
        "desc": "Pasiva: proyectiles +35% más rápidos y 25% crítico (×1.75 daño).",
    },
    "amuleto_vampirico": {
        "id": "amuleto_vampirico",
        "name": "Amuleto Vampírico",
        "short": "Vampiro",
        "kind": "passive",
        "cooldown": 0.0,
        "color": (245, 70, 95),
        "desc": "Pasiva: cada enemigo derrotado te cura +6 HP.",
        "miniboss_drop": True,
    },
    "anillo_ceniza": {
        "id": "anillo_ceniza",
        "name": "Anillo de Ceniza",
        "short": "Ceniza",
        "kind": "passive",
        "cooldown": 0.0,
        "color": (255, 130, 52),
        "desc": "Pasiva: al recibir daño desatas una gran explosión de fuego (195px).",
        "miniboss_drop": True,
    },
    "nucleo_solipsia": {
        "id": "nucleo_solipsia",
        "name": "Núcleo de Solipsia",
        "short": "Eco x2",
        "kind": "passive",
        "cooldown": 0.0,
        "color": (255, 232, 118),
        "desc": "Pasiva única de Solipsia: cada 3 ataques dispara 2 ecos prismáticos extra.",
        "miniboss_drop": True,
    },
}

ACTIVE_RELIC_IDS = [rid for rid, cfg in RELIC_CATALOG.items() if cfg["kind"] == "active"]
PASSIVE_RELIC_IDS = [rid for rid, cfg in RELIC_CATALOG.items() if cfg["kind"] == "passive"]
ALL_RELIC_IDS = list(RELIC_CATALOG.keys())

_RELIC_TEX_CACHE: dict[str, arcade.Texture] = {}


def get_relic_texture(relic_id: str) -> arcade.Texture:
    """Genera un ícono procedural limpio y distintivo (40x40) para cada reliquia."""
    if relic_id in _RELIC_TEX_CACHE:
        return _RELIC_TEX_CACHE[relic_id]

    cfg = RELIC_CATALOG.get(relic_id, RELIC_CATALOG["sombrero_estampida"])
    col = cfg["color"]
    img = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Fondo halo suave
    d.ellipse((3, 3, 37, 37), fill=(col[0], col[1], col[2], 55), outline=(col[0], col[1], col[2], 210), width=2)

    if relic_id == "sombrero_estampida":
        # Sombrero mágico con cuernos dorados de embestida
        d.ellipse((6, 23, 34, 32), fill=(120, 62, 34, 255), outline=(255, 205, 92, 255), width=2)
        d.polygon([(12, 25), (20, 8), (28, 25)], fill=(152, 74, 38, 255), outline=(255, 210, 95, 255))
        d.polygon([(12, 18), (4, 10), (9, 10), (15, 16)], fill=(248, 238, 210, 255))
        d.polygon([(28, 18), (36, 10), (31, 10), (25, 16)], fill=(248, 238, 210, 255))
    elif relic_id == "reloj_arena_aion":
        # Reloj de arena cian-dorado
        d.rectangle((11, 8, 29, 11), fill=(240, 200, 95, 255))
        d.rectangle((11, 29, 29, 32), fill=(240, 200, 95, 255))
        d.polygon([(12, 11), (28, 11), (20, 20)], fill=(96, 236, 245, 225), outline=(220, 255, 255, 255))
        d.polygon([(20, 20), (12, 29), (28, 29)], fill=(64, 175, 215, 225), outline=(220, 255, 255, 255))
    elif relic_id == "espejo_aporia":
        # Espejo prismático ovalado magenta
        d.ellipse((11, 7, 29, 29), fill=(235, 185, 255, 235), outline=(255, 255, 255, 255), width=2)
        d.line((15, 13, 24, 22), fill=(255, 255, 255, 255), width=2)
        d.rectangle((18, 29, 22, 35), fill=(215, 170, 95, 255))
    elif relic_id == "capa_eclipse":
        # Capa oscura con luna eclipse dorada
        d.polygon([(10, 32), (14, 10), (26, 10), (30, 32), (20, 28)], fill=(48, 32, 92, 255), outline=(236, 194, 82, 255))
        d.ellipse((15, 14, 25, 24), fill=(236, 194, 82, 255))
        d.ellipse((18, 14, 26, 23), fill=(48, 32, 92, 255))
    elif relic_id == "grimoire_nova":
        # Grimorio ardiente
        d.rounded_rectangle((10, 9, 30, 31), radius=3, fill=(145, 38, 24, 255), outline=(255, 195, 85, 255), width=2)
        d.ellipse((15, 15, 25, 25), fill=(255, 195, 65, 255))
        d.ellipse((18, 18, 22, 22), fill=(255, 255, 230, 255))
    elif relic_id == "corona_orbita":
        # Corona solar con 2 orbes
        d.polygon([(9, 26), (11, 14), (16, 20), (20, 11), (24, 20), (29, 14), (31, 26)], fill=(255, 212, 75, 255), outline=(255, 250, 215, 255))
        d.ellipse((5, 9, 11, 15), fill=(255, 245, 165, 255))
        d.ellipse((29, 9, 35, 15), fill=(255, 245, 165, 255))
    elif relic_id == "botas_mercurio":
        # Bota alada celeste
        d.polygon([(12, 11), (20, 11), (20, 24), (31, 26), (31, 31), (12, 31)], fill=(65, 175, 225, 255), outline=(225, 252, 255, 255))
        d.polygon([(9, 16), (4, 11), (13, 13)], fill=(255, 255, 255, 255))
    elif relic_id == "lente_cuasar":
        # Lente/mira dorada de cuásar
        d.ellipse((10, 10, 30, 30), outline=(255, 220, 90, 255), width=3)
        d.line((20, 6, 20, 34), fill=(255, 245, 195, 230), width=2)
        d.line((6, 20, 34, 20), fill=(255, 245, 195, 230), width=2)
        d.ellipse((17, 17, 23, 23), fill=(255, 95, 65, 255))
    elif relic_id == "amuleto_vampirico":
        # Gema carmesí en colgante
        d.polygon([(20, 8), (30, 20), (20, 33), (10, 20)], fill=(220, 32, 62, 255), outline=(255, 195, 205, 255))
        d.polygon([(20, 13), (24, 20), (20, 27), (16, 20)], fill=(255, 135, 155, 255))
    elif relic_id == "nucleo_solipsia":
        # Prisma solar único de Solipsia con doble anillo de ecos
        d.ellipse((7, 7, 33, 33), outline=(255, 232, 118, 240), width=2)
        d.polygon([(20, 7), (31, 20), (20, 33), (9, 20)], fill=(255, 224, 96, 245), outline=(255, 255, 240, 255))
        d.ellipse((16, 16, 24, 24), fill=(255, 255, 255, 255))
        d.ellipse((5, 17, 10, 22), fill=(245, 165, 255, 255))
        d.ellipse((30, 17, 35, 22), fill=(245, 165, 255, 255))
    else:  # anillo_ceniza
        d.ellipse((11, 12, 29, 30), outline=(255, 136, 52, 255), width=4)
        d.ellipse((16, 7, 24, 15), fill=(255, 225, 95, 255), outline=(255, 95, 35, 255))

    tex = arcade.Texture(name=f"relic_tex_{relic_id}", image=img)
    _RELIC_TEX_CACHE[relic_id] = tex
    return tex


def pick_random_relic_id(
    owned_ids: set[str] | None = None,
    rng=None,
    prefer_kind: str | None = None,
    exclude_ids: set[str] | None = None,
) -> str:
    """Elige una reliquia que el equipo aún no posea, evitando duplicados con drops exclusivos de Mini-Bosses."""
    owned = (owned_ids or set()) | (exclude_ids or set())
    chooser = rng or random
    if prefer_kind == "active":
        pool = [r for r in ACTIVE_RELIC_IDS if r not in owned] or [r for r in ACTIVE_RELIC_IDS if r not in (owned_ids or set())] or list(ACTIVE_RELIC_IDS)
    elif prefer_kind == "passive":
        # Priorizar pasivas de cofre (como Lente del Cuásar / Corona de Órbita) antes que los drops exclusivos de Mini-Bosses
        chest_first = [r for r in PASSIVE_RELIC_IDS if r not in owned and not RELIC_CATALOG[r].get("miniboss_drop")]
        pool = chest_first or [r for r in PASSIVE_RELIC_IDS if r not in owned] or list(PASSIVE_RELIC_IDS)
    else:
        pool = [r for r in ALL_RELIC_IDS if r not in owned] or list(ALL_RELIC_IDS)
    return chooser.choice(pool)


class RelicPickup(arcade.Sprite):
    """Objeto Reliquia tirado en el suelo con flotación animada y tarjeta de vista previa al acercarse."""

    PICKUP_RADIUS = 64.0

    def __init__(self, x: float, y: float, relic_id: str):
        super().__init__(get_relic_texture(relic_id))
        self.relic_id = relic_id
        self.cfg = RELIC_CATALOG[relic_id]
        self.base_x = x
        self.base_y = y
        self.center_x = x
        self.center_y = y
        self._bob_t = random.uniform(0.0, 6.28)

        self._name_txt = arcade.Text(self.cfg["name"], x, y + 48, self.cfg["color"], 10, anchor_x="center", bold=True)
        self._desc_txt = arcade.Text(self.cfg["desc"], x, y + 34, arcade.color.WHITE, 8, anchor_x="center")
        self._prompt_txt = arcade.Text("", x, y - 34, arcade.color.GOLD, 9, anchor_x="center", bold=True)

    def update_pickup(self, delta_time: float):
        self._bob_t += delta_time * 3.6
        self.center_y = self.base_y + math.sin(self._bob_t) * 4.5

    def get_nearby_player(self, players):
        best = None
        best_d = self.PICKUP_RADIUS
        for p in players:
            if not p.is_alive:
                continue
            d = math.hypot(p.center_x - self.base_x, p.center_y - self.base_y)
            if d <= best_d:
                best_d = d
                best = p
        return best

    def draw_overlay(self, players):
        col = self.cfg["color"]
        pulse = 22.0 + math.sin(self._bob_t * 1.4) * 3.0
        arcade.draw_circle_outline(self.base_x, self.base_y, pulse, (col[0], col[1], col[2], 185), 2.0)

        if self.get_nearby_player(players) is None:
            return

        # Tarjeta flotante de vista previa sobre la reliquia
        box_w, box_h = 310, 42
        bx = self.base_x - box_w / 2
        by = self.base_y + 26
        arcade.draw_lbwh_rectangle_filled(bx, by, box_w, box_h, (18, 14, 28, 232))
        arcade.draw_lbwh_rectangle_outline(bx, by, box_w, box_h, col, 1.8)

        kind_tag = f"ACTIVA [{controls.get_label('relic_p1')}]" if self.cfg["kind"] == "active" else "PASIVA"
        self._name_txt.text = f"{self.cfg['name']}  ({kind_tag})"
        self._name_txt.x, self._name_txt.y = self.base_x, by + 24
        self._name_txt.draw()

        self._desc_txt.x, self._desc_txt.y = self.base_x, by + 9
        self._desc_txt.draw()

        self._prompt_txt.text = f"[{controls.get_label('interact_p1')} / X] Equipar Reliquia"
        self._prompt_txt.x, self._prompt_txt.y = self.base_x, self.base_y - 34
        self._prompt_txt.draw()
