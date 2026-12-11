import random
from collections import deque
from src.dungeon.room import Room
from src.config import (
    TILE_SIZE,
    CHEST_GOLD_NORMAL,
    CHEST_GOLD_EPIC,
    get_stage_scaling,
)

# Patrones de pilares seguros (evitan puertas centrales (10,0), (10,10), (0,5), (19,5) y centro (10,5))
PILLAR_PATTERNS = [
    [(5, 3), (5, 7), (14, 3), (14, 7)],
    [(7, 5), (13, 5)],
    [(6, 3), (6, 7), (13, 3), (13, 7), (8, 5), (12, 5)],
    [(4, 4), (4, 6), (15, 4), (15, 6)],
    [(7, 3), (12, 3), (7, 7), (12, 7)],
    [(6, 2), (13, 2), (6, 8), (13, 8), (10, 3), (10, 7)],
]


class Dungeon:
    """Mazmorra procedural aleatoria para cada nivel de la Tumba de Tabula."""

    def __init__(self, stage: int = 1, num_players: int = 1, seed: int | None = None):
        self.stage = max(1, stage)
        self.num_players = max(1, num_players)
        self.scaling = get_stage_scaling(self.stage, self.num_players)
        self.rng = random.Random(seed)
        self.rooms: dict[tuple[int, int], Room] = {}
        self.current_coords = (0, 0)
        self.boss_coords: tuple[int, int] = (0, 1)
        self._generate_floor()

    def _generate_graph(self, target_normal_rooms: int) -> tuple[set[tuple[int, int]], tuple[int, int], tuple[int, int]]:
        """Genera un grafo conectado aleatorio y reserva una sala del Jefe al norte del nodo más lejano."""
        dirs = [(0, 1), (0, -1), (1, 0), (-1, 0)]
        nodes: set[tuple[int, int]] = {(0, 0)}

        attempts = 0
        while len(nodes) < target_normal_rooms and attempts < 300:
            attempts += 1
            base = self.rng.choice(list(nodes))
            dx, dy = self.rng.choice(dirs)
            cand = (base[0] + dx, base[1] + dy)
            # Mantener grafo compacto para el minimapa
            if cand in nodes or not (-2 <= cand[0] <= 2 and -2 <= cand[1] <= 1):
                continue
            # Evitar bloques densos 2x2 para que el mapa tenga pasillos interesantes
            neighbors = sum(1 for ddx, ddy in dirs if (cand[0] + ddx, cand[1] + ddy) in nodes)
            if neighbors <= 2 or self.rng.random() < 0.2:
                nodes.add(cand)

        # Calcular distancias BFS desde (0, 0)
        dist = {(0, 0): 0}
        q = deque([(0, 0)])
        while q:
            curr = q.popleft()
            for dx, dy in dirs:
                nb = (curr[0] + dx, curr[1] + dy)
                if nb in nodes and nb not in dist:
                    dist[nb] = dist[curr] + 1
                    q.append(nb)

        # Colocar la sala del Jefe al NORTE de uno de los nodos más lejanos con celda norte libre
        candidates = [
            n for n in nodes
            if n != (0, 0) and (n[0], n[1] + 1) not in nodes
        ]
        if not candidates:
            candidates = [n for n in nodes if (n[0], n[1] + 1) not in nodes]

        candidates.sort(key=lambda n: (dist.get(n, 0), n[1], self.rng.random()), reverse=True)
        boss_parent = candidates[0]
        boss_coords = (boss_parent[0], boss_parent[1] + 1)
        return nodes, boss_parent, boss_coords

    def _build_trap_room_data(self) -> tuple[list[tuple[int, int]], list[dict]]:
        """Genera una de 3 salas de trampas variadas (todas compatibles con puertas N/S/E/W)."""
        spd = self.scaling["trap_speed_scale"]
        dmg = int(round(20 * self.scaling["trap_damage_scale"]))
        template = self.rng.choice(["fireball_arena", "arrow_crossfire", "crusher_hall"])

        if template == "crusher_hall":
            pillars = [(6, 3), (6, 7), (13, 3), (13, 7)]
            traps = [
                {"type": "crusher", "x": 4.2 * TILE_SIZE, "start_y": 9.1 * TILE_SIZE, "width": 2.4 * TILE_SIZE, "min_y": 2.4 * TILE_SIZE, "speed": 0.9 * spd},
                {"type": "crusher", "x": 15.8 * TILE_SIZE, "start_y": 9.1 * TILE_SIZE, "width": 2.4 * TILE_SIZE, "min_y": 2.4 * TILE_SIZE, "speed": 1.05 * spd},
                {"type": "fireball", "x": 10.5 * TILE_SIZE, "y": 7.5 * TILE_SIZE, "vx": 3.0 * spd, "vy": 2.4 * spd, "size": 22, "damage": dmg},
            ]
            return pillars, traps

        if template == "arrow_crossfire":
            pillars = [(7, 4), (7, 6), (12, 4), (12, 6)]
            interval = max(0.85, 1.45 / spd)
            traps = [
                {"type": "arrow_box", "x": 5.5 * TILE_SIZE, "y": 9.3 * TILE_SIZE, "dx": 0, "dy": -1, "interval": interval, "speed": 6.5 * spd, "damage": dmg},
                {"type": "arrow_box", "x": 14.5 * TILE_SIZE, "y": 9.3 * TILE_SIZE, "dx": 0, "dy": -1, "interval": interval * 1.15, "speed": 6.5 * spd, "damage": dmg},
                {"type": "fireball", "x": 10.5 * TILE_SIZE, "y": 3.5 * TILE_SIZE, "vx": -2.8 * spd, "vy": 2.8 * spd, "size": 20, "damage": dmg},
            ]
            return pillars, traps

        # fireball_arena
        pillars = [(5, 3), (14, 3), (5, 7), (14, 7)]
        traps = [
            {"type": "fireball", "x": 7.5 * TILE_SIZE, "y": 7.5 * TILE_SIZE, "vx": 3.0 * spd, "vy": 2.5 * spd, "size": 22, "damage": dmg},
            {"type": "fireball", "x": 12.5 * TILE_SIZE, "y": 3.5 * TILE_SIZE, "vx": -2.9 * spd, "vy": 3.1 * spd, "size": 20, "damage": dmg},
            {"type": "fireball", "x": 8.0 * TILE_SIZE, "y": 3.2 * TILE_SIZE, "vx": 3.3 * spd, "vy": -2.6 * spd, "size": 24, "damage": dmg},
        ]
        return pillars, traps

    def _random_enemy_spawns(self, count: int, pillars: list[tuple[int, int]]) -> list[tuple[int, int]]:
        pillar_set = set(pillars)
        # Celdas seguras lejos de bordes y puertas centrales
        forbidden_cells = {
            (10, 1), (10, 2), (10, 8), (10, 9),
            (1, 5), (2, 5), (17, 5), (18, 5),
            (10, 5),  # Cofre central
        }
        spawns: list[tuple[int, int]] = []
        used_cells: set[tuple[int, int]] = set()
        for _ in range(count):
            for _attempt in range(40):
                col = self.rng.randint(3, 16)
                row = self.rng.randint(2, 8)
                cell = (col, row)
                if cell in pillar_set or cell in forbidden_cells or cell in used_cells:
                    continue
                used_cells.add(cell)
                spawns.append((int(col * TILE_SIZE + TILE_SIZE / 2), int(row * TILE_SIZE + TILE_SIZE / 2)))
                break
        return spawns

    def _generate_floor(self):
        target_normal = max(5, self.scaling["room_count"] - 1)
        normal_nodes, boss_parent, boss_coords = self._generate_graph(target_normal)
        self.boss_coords = boss_coords

        all_nodes = set(normal_nodes) | {boss_coords}
        directions = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}

        # Distancias BFS desde (0, 0) para elegir sala épica y sala de trampas
        dist = {(0, 0): 0}
        q = deque([(0, 0)])
        while q:
            curr = q.popleft()
            for dx, dy in directions.values():
                nb = (curr[0] + dx, curr[1] + dy)
                if nb in normal_nodes and nb not in dist:
                    dist[nb] = dist[curr] + 1
                    q.append(nb)

        non_start = [n for n in normal_nodes if n != (0, 0)]
        non_start_sorted = sorted(non_start, key=lambda n: (dist.get(n, 0), self.rng.random()), reverse=True)

        epic_coords = non_start_sorted[0] if non_start_sorted else None
        trap_candidates = [n for n in non_start_sorted if n != epic_coords]
        trap_coords = self.rng.choice(trap_candidates) if trap_candidates else None

        gold_normal = CHEST_GOLD_NORMAL + self.scaling["gold_bonus"]
        gold_epic = CHEST_GOLD_EPIC + self.scaling["gold_bonus"]

        for coords in all_nodes:
            x, y = coords
            doors = set()
            if coords == boss_coords:
                # La sala del jefe solo conecta por el Sur con boss_parent (Norte reservado a la Puerta Grande)
                doors.add("S")
            else:
                for d_name, (dx, dy) in directions.items():
                    nb = (x + dx, y + dy)
                    if nb == boss_coords:
                        if coords == boss_parent and d_name == "N":
                            doors.add("N")
                    elif nb in normal_nodes:
                        doors.add(d_name)

            if coords == (0, 0):
                self.rooms[coords] = Room(
                    coords=coords,
                    doors=doors,
                    enemy_spawns=[],
                    pillars=[(5, 3), (5, 7), (14, 3), (14, 7)],
                    shop_pos=(7.5 * TILE_SIZE, 7.5 * TILE_SIZE),
                )
            elif coords == boss_coords:
                self.rooms[coords] = Room(
                    coords=coords,
                    doors=doors,
                    enemy_spawns=[],
                    pillars=[],
                    is_boss_room=True,
                )
            elif coords == trap_coords:
                pillars, traps = self._build_trap_room_data()
                self.rooms[coords] = Room(
                    coords=coords,
                    doors=doors,
                    enemy_spawns=[],
                    pillars=pillars,
                    trap_configs=traps,
                    chest_config={"x": 10.5 * TILE_SIZE, "y": 5.5 * TILE_SIZE, "rarity": "normal", "gold": gold_normal},
                )
            else:
                pillars = list(self.rng.choice(PILLAR_PATTERNS))
                base_enemies = self.rng.randint(2, 4) + self.scaling["extra_enemies"]
                if coords == epic_coords:
                    base_enemies = min(7, base_enemies + 1)
                enemy_spawns = self._random_enemy_spawns(min(7, base_enemies), pillars)
                is_epic = coords == epic_coords
                self.rooms[coords] = Room(
                    coords=coords,
                    doors=doors,
                    enemy_spawns=enemy_spawns,
                    pillars=pillars,
                    chest_config={
                        "x": 10.5 * TILE_SIZE,
                        "y": 5.5 * TILE_SIZE,
                        "rarity": "epic" if is_epic else "normal",
                        "gold": gold_epic if is_epic else gold_normal,
                    },
                )

    @property
    def current_room(self) -> Room:
        return self.rooms[self.current_coords]

    def move_to(self, direction: str) -> bool:
        if direction not in self.current_room.doors:
            return False
        deltas = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}
        dx, dy = deltas[direction]
        next_coords = (self.current_coords[0] + dx, self.current_coords[1] + dy)

        if next_coords in self.rooms:
            self.current_coords = next_coords
            return True
        return False
