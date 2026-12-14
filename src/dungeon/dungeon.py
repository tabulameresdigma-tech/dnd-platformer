import random
from collections import deque
from src.dungeon.room import Room
from src.dungeon.mnemosiel import MnemosielNPC
from src.config import (
    TILE_SIZE,
    CHEST_GOLD_NORMAL,
    CHEST_GOLD_EPIC,
    TOTAL_CAMPAIGN_STAGES,
    get_stage_scaling,
)

# Perfiles de tamaño de sala (estándar 1 pantalla + largas/grandes con cámara tipo Binding of Isaac)
ROOM_SIZE_PROFILES = {
    "standard": (20, 11),  # 960x540 (1 pantalla)
    "wide":     (32, 11),  # 1536x540 (corredor largo horizontal)
    "tall":     (20, 18),  # 960x864 (salón alto vertical)
    "grand":    (28, 16),  # 1344x768 (gran salón 2D)
}

# Composiciones temáticas de salas: salas puras de un arquetipo + escuadrones tácticos combinados
ENCOUNTER_THEMES = {
    "melee_only": {
        "label": "Sala de Choque — ¡Solo guerreros cuerpo a cuerpo!",
        "pool": ["melee"],
        "color": (255, 115, 95),
        "count_mult": 1.0,
    },
    "mage_only": {
        "label": "Círculo de Magos — ¡Solo hechiceros arcanos!",
        "pool": ["ranged"],
        "color": (205, 130, 255),
        "count_mult": 1.0,
    },
    "ninja_only": {
        "label": "Emboscada Ninja — ¡Acechadores ágiles!",
        "pool": ["flanker"],
        "color": (255, 185, 80),
        "count_mult": 1.0,
    },
    "sniper_nest": {
        "label": "Nido de Francotiradores — ¡Esquiva las miras láser!",
        "pool": ["sniper"],
        "color": (110, 235, 175),
        "count_mult": 0.85,
    },
    "tank_yard": {
        "label": "Patio de Tanques — ¡Cuidado con los espadones pesados!",
        "pool": ["juggernaut"],
        "color": (255, 95, 95),
        "count_mult": 0.55,
    },
    "bull_stampede": {
        "label": "Estampida de Toros — ¡Hazlos chocar contra los muros!",
        "pool": ["charger"],
        "color": (255, 175, 72),
        "count_mult": 0.72,
    },
    "arcane_circle": {
        "label": "Círculo de Arcanistas — ¡Ráfagas y teletransporte!",
        "pool": ["arcanist"],
        "color": (125, 205, 255),
        "count_mult": 0.85,
    },
    "kamikaze_rush": {
        "label": "Furia Kamikaze — ¡Elimínalos antes de que exploten!",
        "pool": ["kamikaze"],
        "color": (255, 110, 55),
        "count_mult": 0.95,
    },
    "slime_pit": {
        "label": "Fosa de Slimes — ¡Se dividen en 2 y luego en 4!",
        "pool": ["slime"],
        "color": (95, 245, 135),
        "count_mult": 0.42,
        "max_count": 4,
    },
    "explosive_slimes": {
        "label": "Caos Pegajoso — ¡Slimes Divisores + Kamikazes!",
        "pool": ["slime", "kamikaze", "kamikaze"],
        "color": (185, 245, 95),
        "count_mult": 0.72,
    },
    "echo_mirage": {
        "label": "Eco del Eclipse — ¡Diablillos de Espejismo!",
        "pool": ["mirage_imp"],
        "color": (236, 194, 82),
        "count_mult": 0.75,
        "max_count": 6,
    },
    "echo_ash": {
        "label": "Eco de la Nova — ¡Piromantes de Ceniza!",
        "pool": ["ash_pyromancer"],
        "color": (255, 146, 56),
        "count_mult": 0.72,
        "max_count": 6,
    },
    "echo_mirror": {
        "label": "Eco de la Paradoja — ¡Centinelas Espejo!",
        "pool": ["mirror_sentinel"],
        "color": (235, 138, 255),
        "count_mult": 0.62,
        "max_count": 5,
    },
    "echo_void": {
        "label": "Eco del Horizonte — ¡Acólitos del Vacío!",
        "pool": ["void_acolyte"],
        "color": (196, 108, 255),
        "count_mult": 0.65,
        "max_count": 5,
    },
    "echo_abyss": {
        "label": "Ecos de la Tumba — ¡Todos los Mini-Ecos de Jefes!",
        "pool": ["mirage_imp", "ash_pyromancer", "mirror_sentinel", "void_acolyte"],
        "color": (245, 210, 255),
        "count_mult": 0.80,
    },
    "tank_snipers": {
        "label": "Muro y Francotiradores — ¡Tanques al frente, miras atrás!",
        "pool": ["juggernaut", "sniper", "sniper"],
        "color": (255, 145, 110),
        "count_mult": 0.85,
    },
    "bull_mages": {
        "label": "Estampida Arcana — ¡Toros + Arcanistas!",
        "pool": ["charger", "arcanist"],
        "color": (245, 185, 120),
        "count_mult": 0.85,
    },
    "melee_mage": {
        "label": "Vanguardia y Magos — ¡Guerreros + Hechiceros!",
        "pool": ["melee", "ranged"],
        "color": (255, 170, 140),
        "count_mult": 1.0,
    },
    "ninja_mage": {
        "label": "Sombras y Hechiceros — ¡Ninjas + Magos!",
        "pool": ["flanker", "ranged"],
        "color": (225, 160, 255),
        "count_mult": 1.0,
    },
    "vanguard_chaos": {
        "label": "Escuadrón de Élite — ¡Todos los arquetipos!",
        "pool": ["juggernaut", "charger", "sniper", "arcanist", "kamikaze", "slime"],
        "color": (255, 215, 110),
        "count_mult": 0.85,
    },
    "mixed": {
        "label": "Escuadrón Combinado — ¡Todos los frentes!",
        "pool": ["melee", "flanker", "ranged", "sniper", "charger", "kamikaze"],
        "color": (120, 230, 255),
        "count_mult": 1.0,
    },
}


class Dungeon:
    """Mazmorra procedural extensa (12–18 salas) con salones grandes, múltiples trampas, Mini-Boss y Tesoros Ocultos."""

    def __init__(self, stage: int = 1, num_players: int = 1, seed: int | None = None):
        self.stage = max(1, stage)
        self.num_players = max(1, num_players)
        self.is_labyrinth = False
        self.scaling = get_stage_scaling(self.stage, self.num_players)
        self.rng = random.Random(seed)
        self.rooms: dict[tuple[int, int], Room] = {}
        self.current_coords = (0, 0)
        self.boss_parent_coords: tuple[int, int] = (0, 0)
        self.boss_coords: tuple[int, int] = (0, 1)
        self.miniboss_coords: tuple[int, int] | None = None
        self.treasure_coords: tuple[int, int] | None = None
        self._generate_floor()

    def _generate_graph(self, target_base_rooms: int, chain_len: int):
        """Genera un grafo de calabozo amplio con pasillos, ramificaciones, sala del Jefe y rama secreta de trampas."""
        dirs = [(0, 1), (0, -1), (1, 0), (-1, 0)]
        nodes: set[tuple[int, int]] = {(0, 0)}

        attempts = 0
        while len(nodes) < target_base_rooms and attempts < 800:
            attempts += 1
            base = self.rng.choice(list(nodes))
            dx, dy = self.rng.choice(dirs)
            cand = (base[0] + dx, base[1] + dy)
            # Grilla amplia (-4..4, -3..3) para calabozos verdaderamente extensos y ramificados
            if cand in nodes or not (-4 <= cand[0] <= 4 and -3 <= cand[1] <= 2):
                continue
            neighbors = sum(1 for ddx, ddy in dirs if (cand[0] + ddx, cand[1] + ddy) in nodes)
            # Favorecer pasillos y ramas reales (evitando bloques cuadrados densos 2x2)
            if neighbors == 1 or (neighbors == 2 and self.rng.random() < 0.16):
                nodes.add(cand)

        # Distancias BFS desde (0, 0)
        dist = {(0, 0): 0}
        parent_map: dict[tuple[int, int], tuple[int, int] | None] = {(0, 0): None}
        q = deque([(0, 0)])
        while q:
            curr = q.popleft()
            for dx, dy in dirs:
                nb = (curr[0] + dx, curr[1] + dy)
                if nb in nodes and nb not in dist:
                    dist[nb] = dist[curr] + 1
                    parent_map[nb] = curr
                    q.append(nb)

        # 1) Colocar la sala del Jefe al NORTE de uno de los nodos más lejanos con celda norte libre
        candidates = [n for n in nodes if n != (0, 0) and (n[0], n[1] + 1) not in nodes]
        if not candidates:
            candidates = [n for n in nodes if (n[0], n[1] + 1) not in nodes]
        candidates.sort(key=lambda n: (dist.get(n, 0), n[1], self.rng.random()), reverse=True)
        boss_parent = candidates[0]
        boss_coords = (boss_parent[0], boss_parent[1] + 1)

        # 2) Añadir una rama secreta garantizada: 1 o 2 salas de trampas encadenadas -> Cámara del Tesoro Oculta
        # Elegir un nodo existente (distinto de boss_parent y boss_coords) desde donde crecer chain_len celdas libres
        vault_chain: list[tuple[int, int]] = []
        branch_anchors = [n for n in nodes if n not in (boss_parent, (0, 0))]
        self.rng.shuffle(branch_anchors)
        branch_anchors.append((0, 0))

        forbidden = set(nodes) | {boss_coords}
        for anchor in branch_anchors:
            # Intentar extender una cadena recta o con giro sin chocar con otras salas
            path: list[tuple[int, int]] = []
            curr = anchor
            ok = True
            for _ in range(chain_len):
                step_dirs = list(dirs)
                self.rng.shuffle(step_dirs)
                picked = None
                for dx, dy in step_dirs:
                    nxt = (curr[0] + dx, curr[1] + dy)
                    if nxt in forbidden or nxt in path:
                        continue
                    if not (-4 <= nxt[0] <= 4 and -3 <= nxt[1] <= 3):
                        continue
                    # Evitar que el tesoro/trampa se pegue accidentalmente a otras salas (salvo su padre inmediato)
                    adj_other = sum(
                        1 for ddx, ddy in dirs
                        if ((nxt[0] + ddx, nxt[1] + ddy) in forbidden or (nxt[0] + ddx, nxt[1] + ddy) in path)
                        and (nxt[0] + ddx, nxt[1] + ddy) != curr
                    )
                    if adj_other == 0:
                        picked = nxt
                        break
                if picked is None:
                    ok = False
                    break
                path.append(picked)
                curr = picked
            if ok and len(path) == chain_len:
                vault_chain = path
                break

        for n in vault_chain:
            nodes.add(n)

        return nodes, boss_parent, boss_coords, vault_chain

    def _build_pillars_for_size(self, cols: int, rows: int) -> list[tuple[int, int]]:
        """Genera pilares seguros para cualquier tamaño de sala sin bloquear puertas ni pasillos centrales."""
        mid_c = cols // 2
        mid_r = rows // 2
        pillars: list[tuple[int, int]] = []
        style = self.rng.choice(["quad_sym", "corridor_ribs", "arena_islands", "diamond_guard"])

        if style == "quad_sym":
            c1, c2 = max(4, cols // 4), min(cols - 5, cols - 1 - cols // 4)
            r1, r2 = max(3, rows // 3), min(rows - 4, rows - 1 - rows // 3)
            pillars = [(c1, r1), (c1, r2), (c2, r1), (c2, r2)]
            if cols >= 28:
                pillars += [(mid_c - 3, r1), (mid_c + 3, r1), (mid_c - 3, r2), (mid_c + 3, r2)]
        elif style == "corridor_ribs":
            for c in range(5, cols - 4, 5):
                if abs(c - mid_c) <= 1:
                    continue
                pillars.append((c, 3))
                pillars.append((c, rows - 4))
                if rows >= 16:
                    pillars.append((c, mid_r - 2))
                    pillars.append((c, mid_r + 2))
        elif style == "arena_islands":
            c_left = max(4, mid_c - max(3, cols // 5))
            c_right = min(cols - 5, mid_c + max(3, cols // 5))
            r_low = max(3, mid_r - max(2, rows // 4))
            r_high = min(rows - 4, mid_r + max(2, rows // 4))
            pillars = [
                (c_left, r_low), (c_left + 1, r_low),
                (c_right, r_low), (c_right - 1, r_low),
                (c_left, r_high), (c_left + 1, r_high),
                (c_right, r_high), (c_right - 1, r_high),
            ]
        else:  # diamond_guard
            pillars = [
                (mid_c - 3, mid_r - 2),
                (mid_c + 3, mid_r - 2),
                (mid_c - 3, mid_r + 2),
                (mid_c + 3, mid_r + 2),
            ]
            if cols >= 28:
                pillars += [(6, mid_r - 2), (6, mid_r + 2), (cols - 7, mid_r - 2), (cols - 7, mid_r + 2)]
            if rows >= 16:
                pillars += [(mid_c - 3, 3), (mid_c + 3, 3), (mid_c - 3, rows - 4), (mid_c + 3, rows - 4)]

        # Limpiar cualquier pilar demasiado cerca de las 4 puertas centrales o del centro exacto
        safe = []
        for c, r in set(pillars):
            if not (2 <= c <= cols - 3 and 2 <= r <= rows - 3):
                continue
            if abs(c - mid_c) <= 1 and (r <= 2 or r >= rows - 3):
                continue
            if abs(r - mid_r) <= 1 and (c <= 2 or c >= cols - 3):
                continue
            if abs(c - mid_c) <= 1 and abs(r - mid_r) <= 1:
                continue
            safe.append((c, r))
        return safe

    def _pick_safe_fireball_pos(self, pillars: list[tuple[int, int]], cols: int, rows: int) -> tuple[float, float]:
        """Elige una posición libre con holgura respecto a TODOS los pilares y muros para evitar bolas atoradas."""
        pillar_set = set(pillars)
        for _ in range(80):
            c = self.rng.randint(3, cols - 4)
            r = self.rng.randint(2, rows - 3)
            # Evitar celda del pilar y sus 8 vecinas inmediatas para que la bola nazca 100% despejada
            near_pillar = any(
                (c + dc, r + dr) in pillar_set
                for dc in (-1, 0, 1)
                for dr in (-1, 0, 1)
            )
            if not near_pillar:
                return (c + 0.5) * TILE_SIZE, (r + 0.5) * TILE_SIZE
        return (cols / 2.0) * TILE_SIZE, (rows / 2.0) * TILE_SIZE

    def _build_trap_room_data(self, cols: int, rows: int) -> tuple[list[tuple[int, int]], list[dict]]:
        """Genera una sala de trampas adaptada al tamaño (incluyendo Tiras de Fuego Giratorias estilo Mario Bros)."""
        spd = self.scaling["trap_speed_scale"]
        dmg = int(round(20 * self.scaling["trap_damage_scale"]))
        template = self.rng.choice(["mario_firebars", "crusher_gauntlet", "arrow_crossfire", "fireball_storm"])
        traps: list[dict] = []

        if template == "mario_firebars":
            # Salón intenso de castillos Mario Bros: Tiras de Fuego Giratorias GRANDES y RÁPIDAS + esferas rebotadoras!
            pillars: list[tuple[int, int]] = []
            mid_r = rows / 2.0
            is_large = (cols > 20 or rows > 11)
            if cols >= 28:
                anchors = [
                    (cols * 0.24, mid_r),
                    (cols * 0.50, mid_r),
                    (cols * 0.76, mid_r),
                ]
            elif rows >= 16:
                anchors = [
                    (cols * 0.50, rows * 0.28),
                    (cols * 0.50, rows * 0.52),
                    (cols * 0.50, rows * 0.74),
                ]
            else:
                anchors = [
                    (cols * 0.30, mid_r),
                    (cols * 0.70, mid_r),
                ]
            for idx, (ac, ar) in enumerate(anchors):
                direction = 1.0 if idx % 2 == 0 else -1.0
                arms = 2 if (self.stage >= 2 and idx == len(anchors) // 2) else 1
                traps.append({
                    "type": "firebar",
                    "x": ac * TILE_SIZE,
                    "y": ar * TILE_SIZE,
                    "orb_count": (9 if is_large else 8) if arms == 1 else 7,
                    "spacing": 26.0,
                    "angular_speed": direction * (2.15 + 0.22 * (idx % 2)) * spd,
                    "start_angle": idx * 1.15,
                    "arms": arms,
                    "damage": dmg,
                })
            # 3–4 esferas rebotadoras en posiciones despejadas
            for _ in range(4 if is_large else 3):
                fx, fy = self._pick_safe_fireball_pos(pillars, cols, rows)
                vx = self.rng.choice((-1.0, 1.0)) * self.rng.uniform(2.9, 3.7) * spd
                vy = self.rng.choice((-1.0, 1.0)) * self.rng.uniform(2.6, 3.4) * spd
                traps.append({"type": "fireball", "x": fx, "y": fy, "vx": vx, "vy": vy, "size": 22, "damage": dmg})
            return pillars, traps

        if template == "crusher_gauntlet":
            pillars = [(max(4, cols // 2 - 4), 3), (min(cols - 5, cols // 2 + 4), rows - 4)]
            is_large = (cols > 20 or rows > 11)
            crusher_cols = [4.5, cols - 4.5] if cols <= 20 else [5.0, cols * 0.35, cols * 0.65, cols - 5.0]
            for idx, cx in enumerate(crusher_cols):
                traps.append({
                    "type": "crusher",
                    "x": cx * TILE_SIZE,
                    "start_y": (rows - 1.9) * TILE_SIZE,
                    "width": 2.4 * TILE_SIZE,
                    "min_y": 2.1 * TILE_SIZE,
                    "speed": (2.20 + 0.35 * (idx % 3)) * spd,
                })
            # Añadir 1 tira de fuego central grande y rápida + 3–5 esferas rebotadoras
            traps.append({
                "type": "firebar",
                "x": (cols * 0.5) * TILE_SIZE,
                "y": (rows * 0.5) * TILE_SIZE,
                "orb_count": 8,
                "spacing": 26.0,
                "angular_speed": 2.25 * spd,
                "start_angle": 0.4,
                "arms": 1,
                "damage": dmg,
            })
            for _ in range(5 if is_large else 3):
                fx, fy = self._pick_safe_fireball_pos(pillars, cols, rows)
                vx = self.rng.choice((-1.0, 1.0)) * self.rng.uniform(2.9, 3.6) * spd
                vy = self.rng.choice((-1.0, 1.0)) * self.rng.uniform(2.5, 3.3) * spd
                traps.append({
                    "type": "fireball",
                    "x": fx,
                    "y": fy,
                    "vx": vx,
                    "vy": vy,
                    "size": 22,
                    "damage": dmg,
                })
            return pillars, traps

        if template == "arrow_crossfire":
            pillars = self._build_pillars_for_size(cols, rows)[:6]
            is_large = (cols > 20 or rows > 11)
            interval = max(0.72, 1.28 / spd)
            xs = [5.5, cols - 5.5] if cols <= 20 else [5.5, cols * 0.36, cols * 0.64, cols - 5.5]
            for i, ax in enumerate(xs):
                traps.append({
                    "type": "arrow_box",
                    "x": ax * TILE_SIZE,
                    "y": (rows - 1.7) * TILE_SIZE,
                    "dx": 0,
                    "dy": -1,
                    "interval": interval * (1.0 + 0.14 * (i % 3)),
                    "speed": 6.8 * spd,
                    "damage": dmg,
                })
            if rows >= 16:
                for i, ay in enumerate((rows * 0.32, rows * 0.68)):
                    traps.append({
                        "type": "arrow_box",
                        "x": (cols - 1.7) * TILE_SIZE,
                        "y": ay * TILE_SIZE,
                        "dx": -1,
                        "dy": 0,
                        "interval": interval * (1.1 + 0.15 * i),
                        "speed": 6.6 * spd,
                        "damage": dmg,
                    })
            for _ in range(4 if is_large else 3):
                fx, fy = self._pick_safe_fireball_pos(pillars, cols, rows)
                vx = self.rng.choice((-1.0, 1.0)) * self.rng.uniform(2.9, 3.6) * spd
                vy = self.rng.choice((-1.0, 1.0)) * self.rng.uniform(2.6, 3.4) * spd
                traps.append({
                    "type": "fireball",
                    "x": fx,
                    "y": fy,
                    "vx": vx,
                    "vy": vy,
                    "size": 22,
                    "damage": dmg,
                })
            return pillars, traps

        # fireball_storm: muchas esferas despejadas de pilares + tira de fuego grande y rápida central
        pillars = self._build_pillars_for_size(cols, rows)[:6]
        is_large = (cols > 20 or rows > 11)
        traps.append({
            "type": "firebar",
            "x": (cols * 0.5) * TILE_SIZE,
            "y": (rows * 0.5) * TILE_SIZE,
            "orb_count": 8 if not is_large else 7,
            "spacing": 26.0,
            "angular_speed": -2.35 * spd,
            "start_angle": 0.0,
            "arms": 2 if is_large else 1,
            "damage": dmg,
        })
        fb_count = 9 if is_large else 6
        for _ in range(fb_count):
            fx, fy = self._pick_safe_fireball_pos(pillars, cols, rows)
            vx = self.rng.choice((-1.0, 1.0)) * self.rng.uniform(2.9, 3.8) * spd
            vy = self.rng.choice((-1.0, 1.0)) * self.rng.uniform(2.6, 3.5) * spd
            traps.append({"type": "fireball", "x": fx, "y": fy, "vx": vx, "vy": vy, "size": 22, "damage": dmg})
        return pillars, traps

    def _random_enemy_spawns(self, count: int, pillars: list[tuple[int, int]], cols: int, rows: int) -> list[tuple[int, int]]:
        pillar_set = set(pillars)
        mid_c, mid_r = cols // 2, rows // 2
        spawns: list[tuple[int, int]] = []
        used_cells: set[tuple[int, int]] = set()
        for _ in range(count):
            for _attempt in range(50):
                col = self.rng.randint(3, cols - 4)
                row = self.rng.randint(2, rows - 3)
                cell = (col, row)
                if cell in pillar_set or cell in used_cells:
                    continue
                # Mantener margen seguro cerca de las 4 entradas de puertas
                if abs(col - mid_c) <= 1 and (row <= 2 or row >= rows - 3):
                    continue
                if abs(row - mid_r) <= 1 and (col <= 2 or col >= cols - 3):
                    continue
                used_cells.add(cell)
                spawns.append((int(col * TILE_SIZE + TILE_SIZE / 2), int(row * TILE_SIZE + TILE_SIZE / 2)))
                break
        return spawns

    def _generate_floor(self):
        chain_len = 3 if self.stage >= 3 else 2  # [Trampa 1, (Trampa 2), Tesoro Oculto]
        target_base = max(9, self.scaling["room_count"] - 1 - chain_len)
        normal_nodes, boss_parent, boss_coords, vault_chain = self._generate_graph(target_base, chain_len)
        self.boss_parent_coords = boss_parent
        self.boss_coords = boss_coords

        all_nodes = set(normal_nodes) | {boss_coords}
        directions = {"N": (0, 1), "S": (0, -1), "E": (1, 0), "W": (-1, 0)}

        # Distancias BFS desde (0, 0)
        dist = {(0, 0): 0}
        q = deque([(0, 0)])
        while q:
            curr = q.popleft()
            for dx, dy in directions.values():
                nb = (curr[0] + dx, curr[1] + dy)
                if nb in normal_nodes and nb not in dist:
                    dist[nb] = dist[curr] + 1
                    q.append(nb)

        # Identificar Cámara del Tesoro Oculta (al final de la cadena de trampas) y salas de trampas
        trap_set: set[tuple[int, int]] = set()
        treasure_coords: tuple[int, int] | None = None
        if len(vault_chain) >= 2:
            treasure_coords = vault_chain[-1]
            for tr in vault_chain[:-1]:
                trap_set.add(tr)

        # Elegir Sala de Mini-Boss solo en Stages 1..5 (Stages 6 y 7 sin Mini-Boss por ahora para no repetir)
        reserved = {(0, 0), boss_parent, boss_coords} | set(vault_chain)
        if self.stage <= 5:
            miniboss_candidates = [n for n in normal_nodes if n not in reserved]
            miniboss_candidates.sort(key=lambda n: (dist.get(n, 0), self.rng.random()), reverse=True)
            miniboss_coords = miniboss_candidates[0] if miniboss_candidates else None
            if miniboss_coords:
                reserved.add(miniboss_coords)
        else:
            miniboss_coords = None

        # Completar hasta 2–4 salas de trampas por stage
        desired_traps = self.scaling.get("trap_rooms", 2)
        extra_trap_cands = [n for n in normal_nodes if n not in reserved]
        self.rng.shuffle(extra_trap_cands)
        while len(trap_set) < desired_traps and extra_trap_cands:
            trap_set.add(extra_trap_cands.pop())

        self.miniboss_coords = miniboss_coords
        self.treasure_coords = treasure_coords

        # Planificar temas de salas de combate normales: primero salas puras (clásicas + nuevos arquetipos),
        # y conforme te adentras en el calabozo aparecen combinaciones tácticas
        combat_coords = [
            c for c in normal_nodes
            if c not in {(0, 0), treasure_coords, miniboss_coords} and c not in trap_set
        ]
        combat_coords.sort(key=lambda c: (dist.get(c, 0), self.rng.random()))

        # Elegir el Eco de Jefe insignia del Stage actual para garantizar presencia temática
        stage_signature_echo = {
            1: "echo_mirage",
            2: "echo_ash",
            3: "echo_mirror",
            4: "echo_void",
            5: "echo_void",
            6: "echo_mirror",
        }.get(self.stage, "echo_abyss")

        new_pure_themes = ["kamikaze_rush", "slime_pit", "sniper_nest", "tank_yard", "bull_stampede", "arcane_circle"]
        classic_pure_themes = ["melee_only", "mage_only", "ninja_only"]
        self.rng.shuffle(new_pure_themes)
        self.rng.shuffle(classic_pure_themes)
        # Garantizar el Eco insignia del Stage + variedad inmediata de arquetipos nuevos y clásicos
        pure_queue = [
            stage_signature_echo,
            new_pure_themes[0],
            new_pure_themes[1],
            classic_pure_themes[0],
            new_pure_themes[2],
            new_pure_themes[3],
            classic_pure_themes[1],
            new_pure_themes[4],
            new_pure_themes[5],
            classic_pure_themes[2],
        ]
        combo_themes = ["explosive_slimes", "tank_snipers", "bull_mages", "vanguard_chaos", "melee_mage", "ninja_mage", "mixed"]
        if self.stage >= 2:
            combo_themes.append("echo_mirage")
        if self.stage >= 3:
            combo_themes.append("echo_ash")
        if self.stage >= 4:
            combo_themes.append("echo_mirror")
        if self.stage >= 5:
            combo_themes.append("echo_abyss")
        self.rng.shuffle(combo_themes)
        if self.stage >= 5:
            # En stages altos asegurar también una sala combinada de Ecos del Abismo
            combo_themes = ["echo_abyss"] + [t for t in combo_themes if t != "echo_abyss"]

        combat_theme_map: dict[tuple[int, int], str] = {}
        pure_slots = min(len(combat_coords), max(4, (len(combat_coords) * 3) // 5))
        for idx, c in enumerate(combat_coords):
            if idx < pure_slots:
                combat_theme_map[c] = pure_queue[idx % len(pure_queue)]
            else:
                combat_theme_map[c] = combo_themes[(idx - pure_slots) % len(combo_themes)]

        gold_epic = CHEST_GOLD_EPIC + self.scaling["gold_bonus"]
        gold_vault = gold_epic + 30

        for coords in all_nodes:
            x, y = coords
            doors = set()
            if coords == boss_coords:
                doors.add("S")
            else:
                for d_name, (dx, dy) in directions.items():
                    nb = (x + dx, y + dy)
                    if nb == boss_coords:
                        if coords == boss_parent and d_name == "N":
                            doors.add("N")
                    elif nb in normal_nodes:
                        doors.add(d_name)

            boss_door_dir = "N" if coords == boss_parent else None

            if coords == (0, 0):
                self.rooms[coords] = Room(
                    coords=coords,
                    doors=doors,
                    enemy_spawns=[],
                    pillars=[(5, 3), (5, 7), (14, 3), (14, 7)],
                    shop_pos=(7.5 * TILE_SIZE, 7.5 * TILE_SIZE),
                    boss_door_dir=boss_door_dir,
                    stage=self.stage,
                    room_type="start",
                )
            elif coords == boss_coords:
                self.rooms[coords] = Room(
                    coords=coords,
                    doors=doors,
                    enemy_spawns=[],
                    pillars=[],
                    is_boss_room=True,
                    stage=self.stage,
                    room_type="boss",
                )
            elif coords == treasure_coords:
                # Cámara del Tesoro Oculta (tras 1-2 salas de trampas): Cofre Épico garantizado sin relleno!
                self.rooms[coords] = Room(
                    coords=coords,
                    doors=doors,
                    enemy_spawns=[],
                    pillars=[(5, 3), (5, 7), (14, 3), (14, 7)],
                    chest_config={"x": 10.0 * TILE_SIZE, "y": 5.5 * TILE_SIZE, "rarity": "epic", "gold": gold_vault},
                    stage=self.stage,
                    room_type="treasure",
                )
            elif coords == miniboss_coords:
                # Gran Salón de Mini-Boss (28x16 con cámara): Mini-Boss único + pequeña escolta + Cofre Épico
                cols, rows = ROOM_SIZE_PROFILES["grand"]
                pillars = self._build_pillars_for_size(cols, rows)
                stage_mb_order = {
                    1: "centauro",
                    2: "verdugo_solar",
                    3: "relojero_pulsar",
                    4: "tejedora_sombras",
                    5: "solipsia",
                }
                mb_id = stage_mb_order.get(self.stage, self.rng.choice(["solipsia", "centauro", "verdugo_solar", "relojero_pulsar", "tejedora_sombras"]))
                # 1 Mini-Boss central + 2 escoltas ligeras (3 en Stage 5+) para mantener el foco en el Mini-Boss
                escort_count = 3 if self.stage >= 5 else 2
                spawns = self._random_enemy_spawns(escort_count, pillars, cols, rows)
                escort_pool = ["melee", "flanker", "ranged", "sniper"]
                e_types = [escort_pool[i % len(escort_pool)] for i in range(len(spawns))]
                # El Centauro de la Estampida NO tiene cofre: su recompensa única es el Sombrero de la Estampida!
                mb_chest = None if mb_id == "centauro" else {
                    "x": (cols / 2.0) * TILE_SIZE,
                    "y": (rows / 2.0) * TILE_SIZE,
                    "rarity": "epic",
                    "gold": gold_epic,
                }
                self.rooms[coords] = Room(
                    coords=coords,
                    doors=doors,
                    enemy_spawns=spawns,
                    pillars=pillars,
                    chest_config=mb_chest,
                    stage=self.stage,
                    grid_cols=cols,
                    grid_rows=rows,
                    room_type="miniboss",
                    encounter_theme="miniboss",
                    enemy_types=e_types,
                    miniboss_id=mb_id,
                )
            elif coords in trap_set:
                # Salas de trampas: mezcla de estándar y corredores largos/altos con cámara
                if coords == boss_parent:
                    profile = "standard"
                else:
                    profile = self.rng.choice(["standard", "wide", "tall"])
                cols, rows = ROOM_SIZE_PROFILES[profile]
                pillars, traps = self._build_trap_room_data(cols, rows)
                self.rooms[coords] = Room(
                    coords=coords,
                    doors=doors,
                    enemy_spawns=[],
                    pillars=pillars,
                    trap_configs=traps,
                    boss_door_dir=boss_door_dir,
                    stage=self.stage,
                    grid_cols=cols,
                    grid_rows=rows,
                    room_type="trap",
                )
            else:
                # Salas normales de combate: SIN cofres, densidad progresiva por stage y salas temáticas puras/mixtas!
                if coords == boss_parent:
                    profile = "standard"
                else:
                    profile = self.rng.choices(
                        ["standard", "wide", "tall", "grand"],
                        weights=[52, 18, 16, 14],
                        k=1,
                    )[0]
                cols, rows = ROOM_SIZE_PROFILES[profile]
                pillars = self._build_pillars_for_size(cols, rows)
                is_large = (cols > 20 or rows > 11)
                extra = self.scaling["extra_enemies"]
                theme_key = combat_theme_map.get(coords, "mixed")
                tcfg = ENCOUNTER_THEMES[theme_key]
                mult = tcfg.get("count_mult", 1.0)
                max_cap = tcfg.get("max_count", 15 if is_large else 11)
                if is_large:
                    raw_count = self.rng.randint(5, 6) + extra + (1 if self.stage >= 3 else 0)
                    enemy_count = max(2, min(max_cap, int(round(raw_count * mult))))
                else:
                    raw_count = self.rng.randint(3, 4) + extra
                    enemy_count = max(2, min(max_cap, int(round(raw_count * mult))))
                enemy_spawns = self._random_enemy_spawns(enemy_count, pillars, cols, rows)

                pool = tcfg["pool"]
                enemy_types = [pool[i % len(pool)] for i in range(len(enemy_spawns))]

                self.rooms[coords] = Room(
                    coords=coords,
                    doors=doors,
                    enemy_spawns=enemy_spawns,
                    pillars=pillars,
                    chest_config=None,  # Sin cofres en salas normales!
                    boss_door_dir=boss_door_dir,
                    stage=self.stage,
                    grid_cols=cols,
                    grid_rows=rows,
                    room_type="normal",
                    encounter_theme=theme_key,
                    enemy_types=enemy_types,
                )

        # En el Stage 7 (antesalas del Abismo de Tabula), Mnemosiel yace encadenado junto a la puerta del jefe
        if self.stage >= TOTAL_CAMPAIGN_STAGES and boss_parent in self.rooms:
            antechamber = self.rooms[boss_parent]
            antechamber.mnemosiel = MnemosielNPC(12.2 * TILE_SIZE, 9.15 * TILE_SIZE, unlocked=False)
            antechamber.interactive_list.append(antechamber.mnemosiel)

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
