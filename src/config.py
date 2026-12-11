import arcade

# Ventana y mapa
SCREEN_WIDTH = 960
SCREEN_HEIGHT = 540
SCREEN_TITLE = "Angel Dungeon — La Tumba de Tabula"
TILE_SIZE = 48

# Físicas y combate
SPELL_SPEED = 10.0
SPELL_COOLDOWN = 0.25
SPECIAL_COOLDOWN = 3.0
HEAL_RADIUS = 200
CONTROLLER_DEADZONE = 0.25

# Colores base
COLOR_FLOOR = (38, 34, 48)
COLOR_WALL = (75, 68, 92)
COLOR_ENEMY = (180, 50, 70)
COLOR_DOOR_LOCKED = (160, 40, 40)
COLOR_DOOR_OPEN = (60, 180, 90)

# Configuración de las 5 clases
ANGEL_CLASSES = {
    "fuego":      {"rol": "DPS Explosivo", "color": arcade.color.ORANGE_RED,   "hp": 100, "speed": 4.8, "damage": 25},
    "oscuridad":  {"rol": "DPS Crítico",   "color": arcade.color.BLUE_VIOLET,  "hp": 105, "speed": 5.2, "damage": 22},
    "naturaleza": {"rol": "Healer",        "color": arcade.color.SPRING_GREEN, "hp": 125, "speed": 4.5, "damage": 14},
    "rayo":       {"rol": "Control",       "color": arcade.color.YELLOW,       "hp": 150, "speed": 4.2, "damage": 16},
    "caballero":  {"rol": "Tanque Melee",  "color": arcade.color.STEEL_BLUE,   "hp": 240, "speed": 4.3, "damage": 35},
}

CLASS_KEYS = list(ANGEL_CLASSES.keys())

# Enemigo básico
ENEMY_HP = 60
ENEMY_SPEED = 1.8
ENEMY_DAMAGE = 15

# Tesoros, pociones y tienda cooperativa
CHEST_GOLD_NORMAL = 25
CHEST_GOLD_EPIC = 60
CHEST_INTERACT_RADIUS = 58
SHOP_INTERACT_RADIUS = 74
MAX_POTIONS = 3
MAX_POTIONS_PER_STAGE = 3
POTION_HEAL_AMOUNT = 50

SHOP_UPGRADES = [
    {
        "id": "damage",
        "name": "Filo / Bastón Encantado",
        "desc": "+5 daño base por nivel",
        "costs": [30, 60, 100],
        "repeatable": False,
    },
    {
        "id": "max_hp",
        "name": "Armadura Rúnica",
        "desc": "+30 HP máx. y cura +30",
        "costs": [30, 60, 100],
        "repeatable": False,
    },
    {
        "id": "speed",
        "name": "Botas de Prisa",
        "desc": "+0.5 velocidad de movimiento",
        "costs": [25, 50, 85],
        "repeatable": False,
    },
    {
        "id": "cooldown",
        "name": "Foco Arcano",
        "desc": "-15% cooldown de habilidad especial",
        "costs": [40, 80],
        "repeatable": False,
    },
    {
        "id": "heal",
        "name": "Poción de Vida",
        "desc": "Guarda +1 poción (+50 HP al usar con E; máx. 3 inv. y 3/nivel)",
        "costs": [20],
        "repeatable": True,
    },
]

# Frases de bienvenida por nivel — La Tumba de Tabula
TOMB_STAGE_INTROS = [
    (
        "UMBRAL DE LA TUMBA DE TABULA",
        "Las antorchas de la Tumba de Tabula arden de nuevo... solo los dignos cruzan sus salones.",
    ),
    (
        "GALERÍA DE LAS CENIZAS",
        "Desciendes más hondo en la Tumba de Tabula. Sus tentáculos ahora canalizan magia oscura.",
    ),
    (
        "SALÓN DE LOS ETERNOS",
        "El eco del bastón de Tabula retumba en la piedra; los guardianes despiertan con más furia.",
    ),
    (
        "CRIPTA DEL FUEGO ANTIGUO",
        "Las runas de la Tumba de Tabula arden con violencia. Cada paso aquí se paga con sangre.",
    ),
    (
        "CÁMARA DEL SELLO PROHIBIDO",
        "Pocos aventureros llegaron tan lejos en la Tumba de Tabula. Preparen sus mejores hechizos.",
    ),
    (
        "ABISMO DE TABULA",
        "Aquí descansan los secretos más antiguos de la Tumba de Tabula. La oscuridad observa todo.",
    ),
]


def get_stage_intro(stage: int) -> tuple[str, str]:
    idx = max(1, stage) - 1
    if idx < len(TOMB_STAGE_INTROS):
        title, phrase = TOMB_STAGE_INTROS[idx]
        return f"NIVEL {stage} — {title}", phrase
    return (
        f"NIVEL {stage} — PROFUNDIDADES DE LA TUMBA DE TABULA",
        f"El piso {stage} de la Tumba de Tabula ruge bajo tus pies. Su maldición se vuelve imparable.",
    )


def get_stage_scaling(stage: int, num_players: int = 1) -> dict:
    """Escalado progresivo de dificultad por nivel y cantidad de jugadores (fácil de ajustar)."""
    s = max(1, stage)
    coop = 1.0 + 0.35 * max(0, num_players - 1)
    return {
        "stage": s,
        "coop": coop,
        "enemy_hp_scale": (1.0 + 0.25 * (s - 1)) * coop,
        "enemy_damage_scale": 1.0 + 0.18 * (s - 1),
        "enemy_speed_scale": min(1.85, 1.0 + 0.08 * (s - 1)),
        "projectile_speed_scale": min(2.05, 1.0 + 0.16 * (s - 1)),
        "mage_proj_damage": max(14, int(round(14 * (1.0 + 0.24 * (s - 1))))),
        "mage_proj_size": min(38, 28 + 2 * (s - 1)),
        "trap_speed_scale": min(1.65, 1.0 + 0.08 * (s - 1)),
        "trap_damage_scale": 1.0 + 0.16 * (s - 1),
        "boss_hp_scale": (1.0 + 0.30 * (s - 1)) * coop,
        "boss_damage_scale": 1.0 + 0.18 * (s - 1),
        "tentacle_count": min(7, 2 + s),  # Nv1: 3, Nv2: 4, Nv3: 5, Nv4: 6, Nv5+: 7
        "tentacle_hp": max(30, int(round((38 + 14 * (s - 1)) * coop))),
        "tentacle_damage": max(12, int(round(15 * (1.0 + 0.20 * (s - 1))))),
        "tentacle_casts_spells": s >= 2,
        "tentacle_spell_interval": max(1.35, 3.1 - 0.30 * max(0, s - 2)),
        "tentacle_spell_damage": max(10, int(round(12 * (1.0 + 0.18 * (s - 1))))),
        "tentacle_spell_speed": min(6.2, 3.3 + 0.35 * max(0, s - 2)),
        "gold_bonus": 10 * (s - 1),
        "extra_enemies": min(3, (s - 1) // 2),
        "room_count": min(11, 6 + s),
    }
