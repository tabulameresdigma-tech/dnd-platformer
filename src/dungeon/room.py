import os
import arcade
from PIL import Image
from src.dungeon.decor import WallSconce
from src.entities.treasure import TreasureChest, ShopkeeperNPC
from src.config import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    TILE_SIZE,
    COLOR_WALL,
    COLOR_FLOOR,
    COLOR_DOOR_LOCKED,
)

# Caché de texturas para el mapa
_TEXTURES_LOADED = False
_FLOOR_TEX = None
_WALL_TEX = None
_DOOR_CLOSED_TEX = None
_DOOR_OPEN_TEX = None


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

    if os.path.exists("assets/tiles/floor_tile.png"):
        _FLOOR_TEX = arcade.load_texture("assets/tiles/floor_tile.png")
    if os.path.exists("assets/tiles/wall_tile.png"):
        _WALL_TEX = arcade.load_texture("assets/tiles/wall_tile.png")

    _DOOR_CLOSED_TEX = _load_transparent_texture("assets/tiles/door_closed.png")
    _DOOR_OPEN_TEX = _load_transparent_texture("assets/tiles/door_open.png")


class DoorTrigger(arcade.Sprite):
    """Puerta interactiva que bloquea o permite el paso según el estado de la sala."""
    def __init__(self, x: float, y: float, direction: str, is_cleared: bool):
        tex = _DOOR_OPEN_TEX if is_cleared else _DOOR_CLOSED_TEX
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
        tex = _DOOR_OPEN_TEX if is_cleared else _DOOR_CLOSED_TEX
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
    ):
        _load_tile_textures()

        self.coords = coords
        self.doors = doors
        self.enemy_spawns = enemy_spawns
        self.pillars = pillars or []
        self.custom_door_cells = custom_door_cells or {}
        self.trap_configs = trap_configs or []
        self.is_boss_room = is_boss_room
        self.cleared = (len(enemy_spawns) == 0) and (not is_boss_room)
        self.visited = False

        self.floor_list = arcade.SpriteList(use_spatial_hash=False)
        self.shadow_list = arcade.SpriteList(use_spatial_hash=False)
        self.wall_list = arcade.SpriteList(use_spatial_hash=True)
        self.door_triggers = arcade.SpriteList(use_spatial_hash=True)
        self.locked_doors = arcade.SpriteList(use_spatial_hash=True)
        self.decor_list = arcade.SpriteList(use_spatial_hash=False)
        self.interactive_list = arcade.SpriteList(use_spatial_hash=False)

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
        cols = SCREEN_WIDTH // TILE_SIZE  # 20
        rows = SCREEN_HEIGHT // TILE_SIZE # 11
        mid_col = cols // 2               # 10
        mid_row = rows // 2               # 5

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
        cols = SCREEN_WIDTH // TILE_SIZE
        rows = SCREEN_HEIGHT // TILE_SIZE
        door_positions = self._get_door_positions()
        door_cells = set(door_positions.values())

        for col in range(cols):
            for row in range(rows):
                x = col * TILE_SIZE + TILE_SIZE / 2
                y = row * TILE_SIZE + TILE_SIZE / 2

                # 1) Piso
                floor_tile = self._create_tile(_FLOOR_TEX, COLOR_FLOOR, x, y)
                self.floor_list.append(floor_tile)

                # 2) Puertas
                door_dir = None
                for d_name, (dc, dr) in door_positions.items():
                    if (col, row) == (dc, dr):
                        door_dir = d_name
                        break

                if door_dir:
                    door_sprite = DoorTrigger(x, y, door_dir, self.cleared)
                    self.door_triggers.append(door_sprite)

                    if not self.cleared:
                        self.locked_doors.append(door_sprite)
                        self.wall_list.append(door_sprite)
                    continue

                # 3) Muros y Pilares
                is_border = col == 0 or col == cols - 1 or row == 0 or row == rows - 1
                is_pillar = (col, row) in self.pillars

                if is_border or is_pillar:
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