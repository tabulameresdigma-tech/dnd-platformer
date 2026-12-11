from src.dungeon.room import Room
from src.config import TILE_SIZE


class Dungeon:
    def __init__(self):
        self.rooms: dict[tuple[int, int], Room] = {}
        self.current_coords = (0, 0)
        self._generate_floor()

    def _generate_floor(self):
        # Muros internos del Mapa de Trampas (rejilla de 20x11)
        trap_maze_pillars = (
            # 1er muro vertical (baja desde arriba, deja paso abajo)
            [(4, r) for r in range(4, 10)]
            # 2do muro vertical (sube desde abajo, deja paso arriba) + bloque inferior
            + [(8, r) for r in range(1, 7)]
            + [(6, 1), (6, 2), (7, 1), (7, 2)]
            # 3er muro vertical (baja desde arriba, deja paso abajo)
            + [(12, r) for r in range(3, 10)]
            # 4to muro vertical (separa la cámara de bolas de fuego de la salida)
            + [(16, r) for r in range(1, 6)]
        )

        # Configuración de las 3 trampas de tu dibujo
        trap_room_traps = [
            # 1) Paredes que se cierran (pasillo 1 y pasillo 3)
            {"type": "crusher", "x": 2.5 * TILE_SIZE, "start_y": 9.3 * TILE_SIZE, "width": 2.8 * TILE_SIZE, "min_y": 2.5 * TILE_SIZE, "speed": 0.9},
            {"type": "crusher", "x": 10.5 * TILE_SIZE, "start_y": 9.3 * TILE_SIZE, "width": 2.8 * TILE_SIZE, "min_y": 2.5 * TILE_SIZE, "speed": 1.1},
            # 2) Caja lanzadora de flechas (pasillo 2, dispara hacia abajo)
            {"type": "arrow_box", "x": 6.5 * TILE_SIZE, "y": 9.4 * TILE_SIZE, "dx": 0, "dy": -1, "interval": 1.4},
            # 3) 3 Bolas de fuego rebotadoras (estrellas en la zona derecha)
            {"type": "fireball", "x": 14.5 * TILE_SIZE, "y": 6.5 * TILE_SIZE, "vx": 3.0, "vy": 2.5, "size": 20},
            {"type": "fireball", "x": 13.8 * TILE_SIZE, "y": 4.5 * TILE_SIZE, "vx": -2.8, "vy": 3.2, "size": 18},
            {"type": "fireball", "x": 14.2 * TILE_SIZE, "y": 2.5 * TILE_SIZE, "vx": 3.4, "vy": -2.6, "size": 26},
        ]

        layout = {
            (0, 0): {
                "enemies": [],
                "pillars": [(5, 3), (5, 7), (14, 3), (14, 7)],
                "shop_pos": (7.5 * TILE_SIZE, 7.5 * TILE_SIZE),
            },
            (0, 1): {
                "enemies": [(200, 380), (760, 380), (480, 400)],
                "pillars": [(8, 5), (12, 5)],
                "chest": {"x": 10.5 * TILE_SIZE, "y": 5.5 * TILE_SIZE, "rarity": "normal"},
            },
            (0, -1): {
                "enemies": [(220, 140), (740, 140), (350, 260), (610, 260)],
                "pillars": [(6, 5), (13, 5)],
                "chest": {"x": 10.5 * TILE_SIZE, "y": 5.5 * TILE_SIZE, "rarity": "normal"},
            },
            # SALA DEL MAPA DE TRAMPAS (Entra desde el Oeste arriba, sale por el Sur derecha)
            (1, 0): {
                "enemies": [],
                "pillars": trap_maze_pillars,
                "custom_doors": {"W": (0, 8), "S": (17, 0)},
                "traps": trap_room_traps,
                "chest": {"x": 17.5 * TILE_SIZE, "y": 3.5 * TILE_SIZE, "rarity": "normal"},
            },
            # Sala destino al superar el Mapa de Trampas (recompensa épica)
            (1, -1): {
                "enemies": [(480, 270)],
                "pillars": [(5, 5), (14, 5)],
                "custom_doors": {"N": (17, 10)},
                "chest": {"x": 10.5 * TILE_SIZE, "y": 5.5 * TILE_SIZE, "rarity": "epic"},
            },
            (-1, 0): {
                "enemies": [(180, 150), (180, 390), (320, 270), (250, 270)],
                "pillars": [(9, 3), (9, 7)],
                "chest": {"x": 10.5 * TILE_SIZE, "y": 5.5 * TILE_SIZE, "rarity": "normal"},
            },
            # SALA DEL JEFE FINAL (Al Norte de la sala (0, 1))
            (0, 2): {
                "enemies": [],
                "pillars": [],
                "is_boss_room": True,
            },
        }

        directions = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}

        for coords, data in layout.items():
            x, y = coords
            doors = set()
            for d_name, (dx, dy) in directions.items():
                if (x + dx, y + dy) in layout:
                    doors.add(d_name)

            self.rooms[coords] = Room(
                coords=coords,
                doors=doors,
                enemy_spawns=data["enemies"],
                pillars=data["pillars"],
                custom_door_cells=data.get("custom_doors"),
                trap_configs=data.get("traps"),
                is_boss_room=data.get("is_boss_room", False),
                chest_config=data.get("chest"),
                shop_pos=data.get("shop_pos"),
            )

    @property
    def current_room(self) -> Room:
        return self.rooms[self.current_coords]

    def move_to(self, direction: str) -> bool:
        deltas = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}
        dx, dy = deltas[direction]
        next_coords = (self.current_coords[0] + dx, self.current_coords[1] + dy)

        if next_coords in self.rooms:
            self.current_coords = next_coords
            return True
        return False