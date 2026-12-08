import arcade

# Ventana y mapa
SCREEN_WIDTH = 960
SCREEN_HEIGHT = 540
SCREEN_TITLE = "Angel Dungeon - Fase 6 (Lobby & Vistas)"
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

# Configuración de las 4 clases de Magos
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
ENEMY_SPEED = 2.2
ENEMY_DAMAGE = 15