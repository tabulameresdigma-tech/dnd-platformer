import math
import random
from collections import deque
import arcade
from PIL import Image, ImageDraw
from src.config import TILE_SIZE, get_stage_scaling
from src.dungeon.mnemosiel import OblivionRiftPortal, SoulFragmentPickup
from src.dungeon.room import Room
from src.entities.enemy import Enemy

_SPIRIT_TEX_CACHE: dict[str, arcade.Texture] = {}

LABYRINTH_PILLAR_PATTERNS = [
    [(5, 3), (5, 7), (14, 3), (14, 7), (10, 3), (10, 7)],
    [(4, 4), (4, 6), (8, 3), (8, 7), (11, 3), (11, 7), (15, 4), (15, 6)],
    [(6, 2), (6, 4), (6, 6), (6, 8), (13, 2), (13, 4), (13, 6), (13, 8)],
    [(5, 5), (14, 5), (8, 3), (11, 3), (8, 7), (11, 7)],
]


def get_corrupted_spirit_texture(archetype: str = "melee") -> arcade.Texture:
    """Textura procedural de Espíritu Corrupto Encadenado (espectro condenado de la Tumba de Tabula)."""
    key = f"corrupted_spirit_{archetype}"
    if key in _SPIRIT_TEX_CACHE:
        return _SPIRIT_TEX_CACHE[key]

    w, h = 52, 56
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    if archetype == "ranged":
        body = (115, 68, 175, 225)
        glow = (210, 125, 255, 240)
        eye = (255, 110, 215, 255)
    elif archetype == "flanker":
        body = (62, 112, 165, 225)
        glow = (125, 225, 255, 240)
        eye = (255, 230, 95, 255)
    else:
        body = (82, 86, 138, 225)
        glow = (165, 190, 245, 235)
        eye = (255, 90, 95, 255)

    # Sombra espectral
    d.ellipse((10, 44, 42, 53), fill=(10, 8, 24, 110))
    # Manto fantasmagórico desgarrado
    d.polygon(
        [(26, 6), (40, 18), (44, 42), (36, 48), (30, 41), (26, 49), (20, 41), (14, 48), (8, 42), (12, 18)],
        fill=body,
        outline=glow,
    )
    # Rostro hueco + ojos brillantes corruptos
    d.ellipse((17, 14, 35, 30), fill=(18, 14, 30, 245))
    d.ellipse((20, 19, 24, 24), fill=eye)
    d.ellipse((28, 19, 32, 24), fill=eye)
    # Cadenas oscuras cruzando el cuerpo del espíritu condenado
    chain = (36, 32, 48, 255)
    d.line([(10, 32), (42, 26)], fill=chain, width=3)
    d.line([(12, 39), (40, 35)], fill=chain, width=3)
    d.ellipse((6, 30, 14, 38), outline=(145, 140, 165, 230), width=2)
    d.ellipse((38, 24, 46, 32), outline=(145, 140, 165, 230), width=2)

    tex = arcade.Texture(name=key, image=img)
    _SPIRIT_TEX_CACHE[key] = tex
    return tex


class CorruptedSpirit(Enemy):
    """Espíritu corrupto encadenado condenado a servir eternamente en el Laberinto del Olvido."""

    def __init__(self, x: float, y: float, enemy_type: str = "melee", **kwargs):
        super().__init__(x, y, enemy_type=enemy_type, **kwargs)
        tex_r = get_corrupted_spirit_texture(enemy_type)
        tex_l = tex_r.flip_left_right()
        self._anims_right = {"idle": [tex_r], "walk": [tex_r], "attack": [tex_r]}
        self._anims_left = {"idle": [tex_l], "walk": [tex_l], "attack": [tex_l]}
        self.texture = tex_r
        self._base_scale = 50.0 / max(1, tex_r.width)
        self.scale = self._base_scale
        self._apply_consistent_hitbox()
        self.is_corrupted_spirit = True


class OblivionLabyrinth:
    """Sub-mazmorra oculta del Stage 7: Laberinto del Olvido donde yacen 4 Fragmentos de Alma."""

    TOTAL_SOULS = 4

    def __init__(self, stage: int = 7, num_players: int = 1, seed: int | None = None):
        self.stage = stage
        self.num_players = max(1, num_players)
        self.is_labyrinth = True
        self.total_souls = self.TOTAL_SOULS
        self.souls_collected = 0
        # Escalado ligeramente más ágil que un piso normal para que el laberinto sea tenso y disfrutable
        base_scaling = get_stage_scaling(max(1, stage - 2), self.num_players)
        self.scaling = dict(base_scaling)
        self.rng = random.Random(seed)
        self.rooms: dict[tuple[int, int], Room] = {}
        self.current_coords = (0, 0)
        self._generate_labyrinth()

    def _random_spirit_spawns(self, count: int, pillars: list[tuple[int, int]]) -> list[tuple[int, int]]:
        pillar_set = set(pillars)
        forbidden = {
            (10, 1), (10, 2), (10, 8), (10, 9),
            (1, 5), (2, 5), (17, 5), (18, 5),
            (10, 5),
        }
        spawns = []
        used = set()
        for _ in range(count):
            for _attempt in range(40):
                col = self.rng.randint(3, 16)
                row = self.rng.randint(2, 8)
                if (col, row) in pillar_set or (col, row) in forbidden or (col, row) in used:
                    continue
                used.add((col, row))
                spawns.append((int(col * TILE_SIZE + TILE_SIZE / 2), int(row * TILE_SIZE + TILE_SIZE / 2)))
                break
        return spawns

    def _generate_labyrinth(self):
        """Genera un laberinto ramificado de 7 salas (entrada + 6 cámaras oscuras con 4 Fragmentos de Alma)."""
        dirs = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}
        nodes: set[tuple[int, int]] = {(0, 0)}
        edges: set[tuple[tuple[int, int], tuple[int, int]]] = set()

        attempts = 0
        while len(nodes) < 7 and attempts < 260:
            attempts += 1
            base = self.rng.choice(list(nodes))
            dx, dy = self.rng.choice(list(dirs.values()))
            cand = (base[0] + dx, base[1] + dy)
            if cand in nodes or not (-2 <= cand[0] <= 2 and -2 <= cand[1] <= 2):
                continue
            # Preferir pasillos de laberinto (árbol con pocas ramas cerradas)
            nodes.add(cand)
            edges.add((base, cand))
            edges.add((cand, base))

        # Calcular distancias BFS para ubicar los 4 Fragmentos de Alma en las cámaras más profundas
        dist = {(0, 0): 0}
        q = deque([(0, 0)])
        while q:
            curr = q.popleft()
            for dx, dy in dirs.values():
                nb = (curr[0] + dx, curr[1] + dy)
                if (curr, nb) in edges and nb not in dist:
                    dist[nb] = dist[curr] + 1
                    q.append(nb)

        other_nodes = [n for n in nodes if n != (0, 0)]
        other_nodes.sort(key=lambda n: (dist.get(n, 0), self.rng.random()), reverse=True)
        soul_rooms = set(other_nodes[:self.TOTAL_SOULS])
        soul_id_counter = 1

        for coords in nodes:
            x, y = coords
            room_doors = set()
            for d_name, (dx, dy) in dirs.items():
                nb = (x + dx, y + dy)
                if (coords, nb) in edges:
                    room_doors.add(d_name)

            if coords == (0, 0):
                # Entrada del Laberinto del Olvido con la Grieta de regreso hacia Mnemosiel
                r = Room(
                    coords=coords,
                    doors=room_doors,
                    enemy_spawns=[],
                    pillars=[(5, 3), (5, 7), (14, 3), (14, 7)],
                    stage=self.stage,
                    is_labyrinth_room=True,
                )
                r.oblivion_rift = OblivionRiftPortal(10.0 * TILE_SIZE, 7.2 * TILE_SIZE, is_return=True)
                r.interactive_list.append(r.oblivion_rift)
                self.rooms[coords] = r
            else:
                pillars = list(self.rng.choice(LABYRINTH_PILLAR_PATTERNS))
                has_soul = coords in soul_rooms
                spirit_count = self.rng.randint(3, 5) if has_soul else self.rng.randint(2, 4)
                spawns = self._random_spirit_spawns(spirit_count, pillars)
                r = Room(
                    coords=coords,
                    doors=room_doors,
                    enemy_spawns=spawns,
                    pillars=pillars,
                    stage=self.stage,
                    is_labyrinth_room=True,
                )
                if has_soul:
                    r.soul_fragment = SoulFragmentPickup(
                        10.0 * TILE_SIZE,
                        5.5 * TILE_SIZE,
                        fragment_id=soul_id_counter,
                        locked=True,
                    )
                    r.interactive_list.append(r.soul_fragment)
                    soul_id_counter += 1
                self.rooms[coords] = r

    @property
    def current_room(self) -> Room:
        return self.rooms[self.current_coords]

    def move_to(self, direction: str) -> bool:
        if direction not in self.current_room.doors:
            return False
        deltas = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}
        dx, dy = deltas[direction]
        nxt = (self.current_coords[0] + dx, self.current_coords[1] + dy)
        if nxt in self.rooms:
            self.current_coords = nxt
            return True
        return False
