from collections import deque
import math
import os
import arcade
from PIL import Image, ImageDraw
from src.dungeon.decor import WallSconce
from src.dungeon.plaque import BossLorePlaque
from src.entities.treasure import TreasureChest, ShopkeeperNPC
from src.paths import resource_path
from src.config import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    TILE_SIZE,
    COLOR_WALL,
    COLOR_FLOOR,
    COLOR_DOOR_LOCKED,
    get_stage_boss_info,
)

# Caché de texturas para el mapa
_TEXTURES_LOADED = False
_FLOOR_TEX = None
_WALL_TEX = None
_DOOR_CLOSED_TEX = None
_DOOR_OPEN_TEX = None
_BOSS_DOOR_TEX_CACHE: dict[tuple[int, bool], arcade.Texture] = {}


def _load_transparent_texture(path):
    """Carga una textura RGBA ya optimizada o remueve fondo blanco si es RGB."""
    if not os.path.exists(path):
        return None
    try:
        pil_img = Image.open(path)
        if pil_img.mode == "RGBA":
            return arcade.load_texture(path)
        pil_img = pil_img.convert("RGBA")
        data = pil_img.getdata()
        new_data = []
        for item in data:
            if item[0] > 200 and item[1] > 200 and item[2] > 200:
                new_data.append((255, 255, 255, 0))
            else:
                new_data.append(item)
        pil_img.putdata(new_data)
        return arcade.Texture(name=path + "_transparent", image=pil_img)
    except Exception as e:
        print(f"No se pudo procesar la transparencia de {path}: {e}")
        return arcade.load_texture(path)


def _load_tile_textures():
    global _TEXTURES_LOADED, _FLOOR_TEX, _WALL_TEX, _DOOR_CLOSED_TEX, _DOOR_OPEN_TEX
    if _TEXTURES_LOADED:
        return
    _TEXTURES_LOADED = True

    floor_path = resource_path("assets/tiles/floor_tile.png")
    wall_path = resource_path("assets/tiles/wall_tile.png")
    if os.path.exists(floor_path):
        _FLOOR_TEX = arcade.load_texture(floor_path)
    if os.path.exists(wall_path):
        _WALL_TEX = arcade.load_texture(wall_path)

    _DOOR_CLOSED_TEX = _load_transparent_texture(resource_path("assets/tiles/door_closed.png"))
    _DOOR_OPEN_TEX = _load_transparent_texture(resource_path("assets/tiles/door_open.png"))


def _get_boss_door_texture(stage: int, is_open: bool) -> arcade.Texture:
    """Genera una puerta temática única (color + emblema astronómico) para la sala del jefe."""
    info = get_stage_boss_info(stage)
    key = (info["stage"], is_open)
    if key in _BOSS_DOOR_TEX_CACHE:
        return _BOSS_DOOR_TEX_CACHE[key]

    dr, dg, db = info["door_color"]
    ar, ag, ab = info["door_accent"]
    theme = info["door_theme"]

    img = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Marco exterior de piedra cósmica
    d.rounded_rectangle((2, 2, 45, 46), radius=8, fill=(24, 20, 34, 255), outline=(ar, ag, ab, 255), width=3)

    if is_open:
        # Portal abierto brillante con el color temático del jefe
        d.rounded_rectangle((7, 7, 40, 44), radius=6, fill=(dr // 2, dg // 2, db // 2, 235), outline=(ar, ag, ab, 210), width=2)
        d.ellipse((12, 12, 36, 38), fill=(ar, ag, ab, 110), outline=(255, 255, 255, 200), width=2)
        d.ellipse((18, 18, 30, 32), fill=(255, 255, 255, 195))
    else:
        # Hoja cerrada sellada con color único por jefe
        d.rounded_rectangle((7, 7, 40, 44), radius=6, fill=(dr, dg, db, 255), outline=(ar, ag, ab, 220), width=2)
        # Línea divisoria de doble hoja
        d.line([(24, 9), (24, 42)], fill=(18, 14, 26, 200), width=2)

    # Emblema astronómico en el centro (también visible como sello superior si está abierta)
    cx, cy = 24, 24 if not is_open else 14
    r = 9 if not is_open else 5
    if theme == "eclipse":
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(ar, ag, ab, 255))
        d.ellipse((cx - r + 3, cy - r + 1, cx + r + 1, cy + r - 1), fill=(18, 14, 30, 255))
    elif theme == "supernova":
        pts = []
        for i in range(12):
            ang = i * (math.tau / 12)
            rad = r + 2 if i % 2 == 0 else max(3, r // 2)
            pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
        d.polygon(pts, fill=(ar, ag, ab, 255), outline=(255, 240, 190, 255))
    elif theme == "pulsar":
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(ar, ag, ab, 255), width=2)
        d.line([(cx - r - 3, cy - r + 2), (cx + r + 3, cy + r - 2)], fill=(220, 255, 255, 255), width=2)
        d.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=(255, 255, 255, 255))
    elif theme == "quasar":
        d.line([(cx, cy - r - 3), (cx, cy + r + 3)], fill=(255, 250, 200, 255), width=3)
        d.ellipse((cx - r + 2, cy - r + 2, cx + r - 2, cy + r - 2), fill=(ar, ag, ab, 255), outline=(255, 255, 255, 255))
    elif theme == "blackhole":
        d.ellipse((cx - r - 2, cy - r // 2, cx + r + 2, cy + r // 2), outline=(ar, ag, ab, 245), width=2)
        d.ellipse((cx - r + 2, cy - r + 2, cx + r - 2, cy + r - 2), fill=(8, 4, 14, 255), outline=(ar, ag, ab, 255), width=2)
    elif theme == "nebula":
        d.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=(ar, ag, ab, 220), outline=(255, 235, 255, 255))
        d.line([(cx, cy - r), (cx, cy + r)], fill=(30, 12, 42, 230), width=2)
    else:  # singularity (Tabula)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255, 255), outline=(ar, ag, ab, 255), width=2)
        d.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=(ar, ag, ab, 255))

    tex = arcade.Texture(name=f"boss_door_{info['stage']}_{'open' if is_open else 'closed'}", image=img)
    _BOSS_DOOR_TEX_CACHE[key] = tex
    return tex


class DoorTrigger(arcade.Sprite):
    """Puerta interactiva que bloquea o permite el paso según el estado de la sala."""
    def __init__(
        self,
        x: float,
        y: float,
        direction: str,
        is_cleared: bool,
        is_boss_door: bool = False,
        stage: int = 1,
    ):
        self.is_boss_door = is_boss_door
        self.stage = stage
        tex = _get_boss_door_texture(stage, is_cleared) if is_boss_door else (_DOOR_OPEN_TEX if is_cleared else _DOOR_CLOSED_TEX)
        if tex:
            super().__init__(tex)
        else:
            super().__init__()
            self.color = arcade.color.LIME_GREEN if is_cleared else COLOR_DOOR_LOCKED

        self.width = TILE_SIZE
        self.height = TILE_SIZE
        self.center_x = x
        self.center_y = y
        self.direction = direction

    def update_state(self, is_cleared: bool):
        tex = _get_boss_door_texture(self.stage, is_cleared) if self.is_boss_door else (_DOOR_OPEN_TEX if is_cleared else _DOOR_CLOSED_TEX)
        if tex:
            self.texture = tex
        else:
            self.color = arcade.color.LIME_GREEN if is_cleared else COLOR_DOOR_LOCKED
        self.width = TILE_SIZE
        self.height = TILE_SIZE


class Room:
    def __init__(
        self,
        coords: tuple[int, int],
        doors: set[str],
        enemy_spawns: list[tuple[int, int]],
        pillars: list[tuple[int, int]] = None,
        custom_door_cells: dict[str, tuple[int, int]] = None,
        trap_configs: list[dict] = None,
        is_boss_room: bool = False,
        chest_config: dict | None = None,
        shop_pos: tuple[float, float] | None = None,
        boss_door_dir: str | None = None,
        stage: int = 1,
        is_labyrinth_room: bool = False,
        grid_cols: int = SCREEN_WIDTH // TILE_SIZE,
        grid_rows: int = SCREEN_HEIGHT // TILE_SIZE,
        room_type: str = "normal",
        encounter_theme: str = "mixed",
        enemy_types: list[str] | None = None,
        miniboss_id: str | None = None,
    ):
        _load_tile_textures()

        self.coords = coords
        self.doors = doors
        self.enemy_spawns = enemy_spawns
        self.encounter_theme = encounter_theme
        self.enemy_types = list(enemy_types) if enemy_types is not None else []
        self.miniboss_id = miniboss_id
        self.pillars = pillars or []
        self.custom_door_cells = custom_door_cells or {}
        self.trap_configs = trap_configs or []
        self.is_boss_room = is_boss_room
        self.boss_door_dir = boss_door_dir
        self.stage = stage
        self.is_labyrinth_room = is_labyrinth_room
        self.room_type = "boss" if is_boss_room else ("labyrinth" if is_labyrinth_room else room_type)
        self.cleared = (len(enemy_spawns) == 0) and (not is_boss_room)
        self.visited = False

        self.floor_list = arcade.SpriteList(use_spatial_hash=False)
        self.shadow_list = arcade.SpriteList(use_spatial_hash=False)
        self.wall_list = arcade.SpriteList(use_spatial_hash=True)
        self.door_triggers = arcade.SpriteList(use_spatial_hash=True)
        self.locked_doors = arcade.SpriteList(use_spatial_hash=True)
        self.decor_list = arcade.SpriteList(use_spatial_hash=False)
        self.interactive_list = arcade.SpriteList(use_spatial_hash=False)
        self.blocked_cells: set[tuple[int, int]] = set()
        self.grid_cols = max(SCREEN_WIDTH // TILE_SIZE, int(grid_cols))
        self.grid_rows = max(SCREEN_HEIGHT // TILE_SIZE, int(grid_rows))
        self.pixel_width = max(SCREEN_WIDTH, self.grid_cols * TILE_SIZE)
        self.pixel_height = max(SCREEN_HEIGHT, self.grid_rows * TILE_SIZE)

        self.chest: TreasureChest | None = None
        if chest_config:
            self.chest = TreasureChest(
                x=chest_config["x"],
                y=chest_config["y"],
                rarity=chest_config.get("rarity", "normal"),
                locked=not self.cleared,
                gold_reward=chest_config.get("gold"),
            )
            self.interactive_list.append(self.chest)

        self.shopkeeper: ShopkeeperNPC | None = None
        if shop_pos:
            self.shopkeeper = ShopkeeperNPC(shop_pos[0], shop_pos[1])
            self.interactive_list.append(self.shopkeeper)

        self.lore_plaque: BossLorePlaque | None = None
        self.mnemosiel = None
        self.oblivion_rift = None
        self.soul_fragment = None
        self.relic_pickups = arcade.SpriteList(use_spatial_hash=False)

        self._build_layout()

    def _create_tile(self, texture, fallback_color, x: float, y: float):
        if texture:
            sprite = arcade.Sprite(texture)
            sprite.width = TILE_SIZE
            sprite.height = TILE_SIZE
        else:
            sprite = arcade.SpriteSolidColor(TILE_SIZE, TILE_SIZE, color=fallback_color)
        sprite.center_x = x
        sprite.center_y = y
        return sprite

    def _get_door_positions(self):
        cols = self.grid_cols
        rows = self.grid_rows
        mid_col = cols // 2
        mid_row = rows // 2

        default_doors = {
            "N": (mid_col, rows - 1),
            "S": (mid_col, 0),
            "E": (cols - 1, mid_row),
            "W": (0, mid_row),
        }
        return {
            d: self.custom_door_cells.get(d, default_doors[d])
            for d in self.doors
        }

    def _build_layout(self):
        cols = self.grid_cols
        rows = self.grid_rows
        door_positions = self._get_door_positions()
        door_cells = set(door_positions.values())

        for col in range(cols):
            for row in range(rows):
                x = col * TILE_SIZE + TILE_SIZE / 2
                y = row * TILE_SIZE + TILE_SIZE / 2

                # 1) Piso
                floor_tile = self._create_tile(_FLOOR_TEX, COLOR_FLOOR, x, y)
                if self.is_labyrinth_room:
                    floor_tile.color = (145, 165, 225, 255)
                elif self.room_type == "treasure":
                    floor_tile.color = (255, 238, 195, 255)
                elif self.room_type == "miniboss":
                    floor_tile.color = (225, 190, 235, 255)
                self.floor_list.append(floor_tile)

                # 2) Puertas
                door_dir = None
                for d_name, (dc, dr) in door_positions.items():
                    if (col, row) == (dc, dr):
                        door_dir = d_name
                        break

                if door_dir:
                    is_boss_door = (door_dir == self.boss_door_dir)
                    door_sprite = DoorTrigger(
                        x,
                        y,
                        door_dir,
                        self.cleared,
                        is_boss_door=is_boss_door,
                        stage=self.stage,
                    )
                    self.door_triggers.append(door_sprite)

                    if not self.cleared:
                        self.locked_doors.append(door_sprite)
                        self.wall_list.append(door_sprite)
                    continue

                # 3) Muros y Pilares
                is_border = col == 0 or col == cols - 1 or row == 0 or row == rows - 1
                is_pillar = (col, row) in self.pillars

                if is_border or is_pillar:
                    self.blocked_cells.add((col, row))
                    wall = self._create_tile(_WALL_TEX, COLOR_WALL, x, y)
                    self.wall_list.append(wall)

                    if row > 0:
                        shadow = arcade.SpriteSolidColor(TILE_SIZE, 14, color=(0, 0, 0, 110))
                        shadow.center_x = x
                        shadow.center_y = y - (TILE_SIZE / 2) - 7
                        self.shadow_list.append(shadow)

        # 4) Generación secuencial de antorchas cada 4 bloques en las paredes
        # Paredes Norte y Sur (recorriendo columnas de 4 en 4)
        for col in range(2, cols - 2, 4):
            for row in [0, rows - 1]:
                if (col, row) not in door_cells:
                    x = col * TILE_SIZE + TILE_SIZE / 2
                    y = row * TILE_SIZE + TILE_SIZE / 2
                    if row == rows - 1:
                        sconce = WallSconce(x, y - TILE_SIZE * 0.15)
                    else:
                        sconce = WallSconce(x, y + TILE_SIZE * 0.15)
                    self.decor_list.append(sconce)

        # Paredes Este y Oeste (recorriendo filas de 4 en 4)
        for row in range(2, rows - 2, 4):
            for col in [0, cols - 1]:
                if (col, row) not in door_cells:
                    x = col * TILE_SIZE + TILE_SIZE / 2
                    y = row * TILE_SIZE + TILE_SIZE / 2
                    if col == cols - 1:
                        sconce = WallSconce(x - TILE_SIZE * 0.15, y)
                    else:
                        sconce = WallSconce(x + TILE_SIZE * 0.15, y)
                    self.decor_list.append(sconce)

        # 5) Placa de lore junto a la puerta temática del jefe
        if self.boss_door_dir and self.boss_door_dir in door_positions:
            dc, dr = door_positions[self.boss_door_dir]
            if self.boss_door_dir == "N":
                px = (dc - 1.35) * TILE_SIZE + TILE_SIZE / 2
                py = (dr - 0.92) * TILE_SIZE + TILE_SIZE / 2
            elif self.boss_door_dir == "S":
                px = (dc - 1.35) * TILE_SIZE + TILE_SIZE / 2
                py = (dr + 0.92) * TILE_SIZE + TILE_SIZE / 2
            elif self.boss_door_dir == "E":
                px = (dc - 0.92) * TILE_SIZE + TILE_SIZE / 2
                py = (dr - 1.35) * TILE_SIZE + TILE_SIZE / 2
            else:
                px = (dc + 0.92) * TILE_SIZE + TILE_SIZE / 2
                py = (dr - 1.35) * TILE_SIZE + TILE_SIZE / 2
            self.lore_plaque = BossLorePlaque(px, py, stage=self.stage)
            self.interactive_list.append(self.lore_plaque)

    def unlock_doors(self):
        if self.cleared:
            return
        self.cleared = True

        # Actualizar aspecto visual de todas las puertas a abiertas
        for door in self.door_triggers:
            if isinstance(door, DoorTrigger):
                door.update_state(True)

        # Remover las puertas bloqueadas de la lista de colisiones (wall_list)
        for lock in list(self.locked_doors):
            if lock in self.wall_list:
                self.wall_list.remove(lock)
        self.locked_doors.clear()

        if self.chest:
            self.chest.unlock()
        if self.soul_fragment:
            self.soul_fragment.unlock()

    def _to_cell(self, x: float, y: float) -> tuple[int, int]:
        col = max(0, min(self.grid_cols - 1, int(x // TILE_SIZE)))
        row = max(0, min(self.grid_rows - 1, int(y // TILE_SIZE)))
        return col, row

    def _cell_center(self, col: int, row: int) -> tuple[float, float]:
        return col * TILE_SIZE + TILE_SIZE / 2.0, row * TILE_SIZE + TILE_SIZE / 2.0

    def has_line_of_sight(self, x1: float, y1: float, x2: float, y2: float, margin: float = 13.0) -> bool:
        """Comprueba si hay línea despejada (con margen físico) entre dos puntos sin tocar muros ni pilares."""
        dx = x2 - x1
        dy = y2 - y1
        dist = math.hypot(dx, dy)
        if dist < 1e-3:
            return True

        steps = max(2, int(dist // 14))
        px = -dy / dist * margin
        py = dx / dist * margin

        for i in range(1, steps):
            t = i / steps
            sx = x1 + dx * t
            sy = y1 + dy * t
            for ox, oy in ((0.0, 0.0), (px, py), (-px, -py)):
                if self._to_cell(sx + ox, sy + oy) in self.blocked_cells:
                    return False
        return True

    def get_next_path_target(self, from_x: float, from_y: float, to_x: float, to_y: float) -> tuple[float, float] | None:
        """Calcula el siguiente punto libre por BFS alrededor de pilares y estructuras."""
        start = self._to_cell(from_x, from_y)
        goal = self._to_cell(to_x, to_y)
        if start == goal:
            return None

        # Si el destino está justo en una celda bloqueada, usar su vecina libre más cercana
        if goal in self.blocked_cells:
            for dc, dr in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                cand = (goal[0] + dc, goal[1] + dr)
                if 0 <= cand[0] < self.grid_cols and 0 <= cand[1] < self.grid_rows and cand not in self.blocked_cells:
                    goal = cand
                    break

        q = deque([goal])
        next_step: dict[tuple[int, int], tuple[int, int] | None] = {goal: None}
        cardinals = ((1, 0), (-1, 0), (0, 1), (0, -1))
        diagonals = ((1, 1), (1, -1), (-1, 1), (-1, -1))

        while q:
            curr = q.popleft()
            if curr == start:
                break
            cx, cy = curr

            for dc, dr in cardinals:
                nb = (cx + dc, cy + dr)
                if (
                    0 <= nb[0] < self.grid_cols
                    and 0 <= nb[1] < self.grid_rows
                    and nb not in next_step
                    and (nb not in self.blocked_cells or nb == start)
                ):
                    next_step[nb] = curr
                    q.append(nb)

            # Diagonales solo si ambas cardinales adyacentes están libres (evita engancharse en esquinas)
            for dc, dr in diagonals:
                nb = (cx + dc, cy + dr)
                if (
                    0 <= nb[0] < self.grid_cols
                    and 0 <= nb[1] < self.grid_rows
                    and nb not in next_step
                    and (nb not in self.blocked_cells or nb == start)
                    and (cx + dc, cy) not in self.blocked_cells
                    and (cx, cy + dr) not in self.blocked_cells
                ):
                    next_step[nb] = curr
                    q.append(nb)

        nxt = next_step.get(start)
        if nxt is None:
            return None
        return self._cell_center(nxt[0], nxt[1])