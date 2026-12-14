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

# Tesoros, pociones y tienda cooperativa (cofres más escasos pero más valiosos)
CHEST_GOLD_NORMAL = 45
CHEST_GOLD_EPIC = 95
CHEST_INTERACT_RADIUS = 58
SHOP_INTERACT_RADIUS = 74
PLAQUE_INTERACT_RADIUS = 76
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

# Catálogo de los 7 Stages y Jefes Cósmico-Filosóficos — La Tumba de Tabula
TOTAL_CAMPAIGN_STAGES = 7

STAGE_BOSS_CATALOG = [
    {
        "stage": 1,
        "stage_name": "Umbral de la Tumba",
        "boss_id": "umbrael",
        "boss_name": "Umbrael",
        "boss_title": "Umbrael, el Eclipse de la Caverna",
        "astro": "Eclipse (un cuerpo que oculta la luz y solo deja ver sombras).",
        "philosophy": "La Alegoría de la Caverna (Platón)",
        "door_theme": "eclipse",
        "door_color": (48, 36, 84),
        "door_accent": (236, 194, 82),
        "history": (
            "Combina Umbra (la sombra más oscura de un eclipse) con la terminación angelical -el. "
            "Umbrael custodia la entrada para filtrar a quienes todavía juzgan el mundo solo por lo que aparenta, "
            "proyectando siluetas y ecos engañosos contra los muros de piedra."
        ),
        "trial": (
            "Aprender a mirar más allá de la ilusión. Umbrael se divide en 3 copias idénticas: "
            "una no proyecta sombra y otra parpadea distinto. Observa los detalles para hallar al original "
            "o destruye sus espejismos hasta derrotar al verdadero."
        ),
    },
    {
        "stage": 2,
        "stage_name": "Galería de las Cenizas",
        "boss_id": "cineris",
        "boss_name": "Cineris",
        "boss_title": "Cineris, la Nova del Devenir",
        "astro": "Supernova (una estrella que muere en cenizas para crear nuevos mundos).",
        "philosophy": "Panta Rhei / Todo fluye (Heráclito)",
        "door_theme": "supernova",
        "door_color": (122, 42, 24),
        "door_accent": (255, 146, 56),
        "history": (
            "De cinis (ceniza en latín) y nova (estrella nueva). Cineris es un astro condenado a estallar "
            "y recomponerse sin fin en la Galería de las Cenizas, castigando a quien cree que un lugar seguro "
            "permanecerá inmóvil para siempre."
        ),
        "trial": (
            "Aceptar el cambio constante. El suelo bajo tus pies muta en ceniza ardiente mientras Cineris "
            "alterna entre Fulgor y Enfriamiento: muévete sin cesar y aprovecha cada transición para atacarla."
        ),
    },
    {
        "stage": 3,
        "stage_name": "Salón de los Eternos",
        "boss_id": "aion",
        "boss_name": "Aión",
        "boss_title": "Aión, el Púlsar del Retorno",
        "astro": "Púlsar (estrella de neutrones que gira emitiendo pulsos idénticos por milenios).",
        "philosophy": "El Eterno Retorno (Nietzsche) y el tiempo cíclico",
        "door_theme": "pulsar",
        "door_color": (24, 88, 110),
        "door_accent": (96, 236, 245),
        "history": (
            "En filosofía griega, Aión es el tiempo circular y eterno. Atrapado en el Salón de los Eternos, "
            "este púlsar repite el mismo pulso cósmico desde hace eras, preguntando si tendrías la voluntad "
            "de revivir el mismo combate una y otra vez sin rendirte."
        ),
        "trial": (
            "Dominar el ritmo y la perseverancia. Sigue con precisión la secuencia de flechas marcada en la pared "
            "para sobrevivir a su pulso letal y luego derrótalo. Deberás superar el bucle 7 veces para romper el ciclo."
        ),
    },
    {
        "stage": 4,
        "stage_name": "Cripta del Fuego Antiguo",
        "boss_id": "nomos",
        "boss_name": "Nomos",
        "boss_title": "Nomos, el Cuásar de Laplace",
        "astro": "Cuásar (el núcleo galáctico más ardiente y energético del universo).",
        "philosophy": "Determinismo vs. Libre Albedrío (El Demonio de Laplace)",
        "door_theme": "quasar",
        "door_color": (132, 86, 18),
        "door_accent": (255, 224, 96),
        "history": (
            "Nomos significa 'ley universal' en griego. Como el Demonio de Laplace, este cuásar primordial cree "
            "conocer la trayectoria exacta de cada átomo y cada hechizo, convencido de que tu derrota ya está escrita."
        ),
        "trial": (
            "Demostrar el libre albedrío y la paciencia. Nomos esquiva cualquier ataque mientras se mueve; "
            "apártate de la línea de su rayo cuásar letal y aprovecha el instante en que se detiene para castigarlo."
        ),
    },
    {
        "stage": 5,
        "stage_name": "Cámara del Sello Prohibido",
        "boss_id": "nihil",
        "boss_name": "Nihil",
        "boss_title": "Nihil, el Horizonte de Sucesos",
        "astro": "Agujero negro / Horizonte de sucesos (el límite del que ni la luz escapa).",
        "philosophy": "Nihilismo y el Absurdo (Nietzsche / Albert Camus)",
        "door_theme": "blackhole",
        "door_color": (44, 18, 66),
        "door_accent": (196, 108, 255),
        "history": (
            "De nihil ('nada'). Sellado en lo profundo de la Tumba, Nihil encarna el peso frío del cosmos: "
            "la tentación de rendirse ante un abismo infinito que intenta absorber tu luz, tu movimiento y tu propósito."
        ),
        "trial": (
            "Resistir al vacío sin rendirse. Un agujero negro móvil te arrastra hacia una muerte segura "
            "mientras soportas una batalla larga de desgaste: aléjate siempre del centro y mantén viva tu lucha."
        ),
    },
    {
        "stage": 6,
        "stage_name": "Santuario de la Paradoja",
        "boss_id": "aporia",
        "boss_name": "Aporía",
        "boss_title": "Aporía, la Nebulosa de la Paradoja",
        "astro": "Nebulosa espejo (nube estelar donde la luz rebota y distorsiona la perspectiva).",
        "philosophy": "La Aporía Socrática ('Solo sé que no sé nada')",
        "door_theme": "nebula",
        "door_color": (106, 26, 92),
        "door_accent": (255, 118, 214),
        "history": (
            "Aporía nombra el callejón sin salida de la razón cuando las certezas se contradicen. "
            "Esta nebulosa envuelve a quienes ya vencieron al vacío para poner a prueba su humildad "
            "reflejando sus propios golpes como un espejo implacable."
        ),
        "trial": (
            "Cuestionar tus propias certezas. Cuando Aporía entra en Fase Paradoja, refleja el daño directo: "
            "detén tus ataques sobre ella, destruye primero los Orbes de Duda y golpéala cuando vuelva a Fase Verdad."
        ),
    },
    {
        "stage": 7,
        "stage_name": "Abismo de Tabula",
        "boss_id": "tabula",
        "boss_name": "Tabula",
        "boss_title": "Tabula, la Singularidad Blanca",
        "astro": "Singularidad / Agujero Blanco (el punto cero del Big Bang donde nace el universo).",
        "philosophy": "Tabula Rasa (Aristóteles / John Locke) — Ser e identidad",
        "door_theme": "singularity",
        "door_color": (196, 190, 212),
        "door_accent": (255, 245, 200),
        "history": (
            "El corazón mismo de la Tumba de Tabula. Es la conciencia primordial del origen: una singularidad "
            "blanca que desea borrar recuerdos, cicatrices y aprendizajes para devolver el cosmos a una pizarra vacía."
        ),
        "trial": (
            "Integrar todo lo aprendido. Cada ataque de Tabula es mortal y su resistencia supera a la de cualquier "
            "guardián. Sobrevive a los ecos de las 6 pruebas anteriores, reúne los Fragmentos de Memoria y escribe tu destino."
        ),
    },
]


def get_stage_boss_info(stage: int) -> dict:
    """Devuelve la ficha completa del stage y su jefe (stages 1..7 con respaldo infinito)."""
    s = max(1, stage)
    if s <= len(STAGE_BOSS_CATALOG):
        return STAGE_BOSS_CATALOG[s - 1]
    base = STAGE_BOSS_CATALOG[(s - 1) % len(STAGE_BOSS_CATALOG)]
    return {
        **base,
        "stage": s,
        "stage_name": f"Eco Infinito {s} — {base['stage_name']}",
        "boss_title": f"{base['boss_title']} (Ascensión {s})",
    }


def get_stage_intro(stage: int) -> tuple[str, str]:
    info = get_stage_boss_info(stage)
    title = f"Stage {info['stage']} ({info['stage_name']}) — {info['boss_title']}"
    phrase = f"• Astro: {info['astro']}"
    return title, phrase


def get_stage_scaling(stage: int, num_players: int = 1) -> dict:
    """Escalado progresivo marcado por nivel y cantidad de jugadores (HP, daño, velocidad y densidad)."""
    s = max(1, stage)
    coop = 1.0 + 0.35 * max(0, num_players - 1)
    d = s - 1
    return {
        "stage": s,
        "coop": coop,
        # HP escala fuerte por stage: S1=1.0x (60), S2=1.63x (98), S3=2.42x (145), S5=4.48x (269), S7=7.18x (431)
        "enemy_hp_scale": (1.0 + 0.55 * d + 0.08 * (d ** 2)) * coop,
        # Daño de contacto: S1=15, S3=25, S5=35, S7=46
        "enemy_damage_scale": 1.0 + 0.34 * d,
        # Velocidad progresiva de enemigos y proyectiles
        "enemy_speed_scale": min(2.0, 1.0 + 0.11 * d),
        "projectile_speed_scale": min(2.25, 1.0 + 0.18 * d),
        # Proyectiles de magos más dañinos y grandes en stages altos
        "mage_proj_damage": max(14, int(round(14 * (1.0 + 0.36 * d)))),
        "mage_proj_size": min(40, 28 + 2 * d),
        "trap_speed_scale": min(1.75, 1.0 + 0.10 * d),
        "trap_damage_scale": 1.0 + 0.24 * d,
        "boss_hp_scale": (1.0 + 0.30 * d) * coop,
        "boss_damage_scale": 1.0 + 0.18 * d,
        "tentacle_count": min(7, 2 + s),
        "tentacle_hp": max(30, int(round((38 + 16 * d) * coop))),
        "tentacle_damage": max(12, int(round(15 * (1.0 + 0.22 * d)))),
        "tentacle_casts_spells": s >= 2,
        "tentacle_spell_interval": max(1.35, 3.1 - 0.30 * max(0, s - 2)),
        "tentacle_spell_damage": max(10, int(round(12 * (1.0 + 0.20 * d)))),
        "tentacle_spell_speed": min(6.2, 3.3 + 0.35 * max(0, s - 2)),
        "gold_bonus": 18 * d,
        # Más enemigos por sala en cada stage: S1=+0 -> S2=+1 -> ... -> S7=+6
        "extra_enemies": min(7, d),
        "room_count": min(18, 11 + s),  # Stage 1: 12 salas -> Stage 7: 18 salas
        "trap_rooms": min(4, 2 + d // 2),  # Stage 1-2: 2, Stage 3-4: 3, Stage 5-7: 4 salas de trampas
    }
