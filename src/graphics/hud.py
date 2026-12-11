import os
import arcade
from src.audio import audio
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, get_stage_intro
from src.paths import resource_path

_ICON_CACHE: dict[str, arcade.Texture | None] = {}


def _load_class_icon(element: str) -> arcade.Texture | None:
    if element in _ICON_CACHE:
        return _ICON_CACHE[element]
    path = resource_path(f"assets/sprites/players/{element}/sprite.png")
    if os.path.exists(path):
        try:
            tex = arcade.load_texture(path)
            _ICON_CACHE[element] = tex
            return tex
        except Exception:
            pass
    _ICON_CACHE[element] = None
    return None


class GameHUD:
    """HUD gráfico con tarjetas por jugador (ícono, HP, cooldown especial, oro) y minimapa."""

    def __init__(self, players: arcade.SpriteList):
        self.card_w = 166
        self.card_h = 44
        self.card_gap = 8
        self.card_y = SCREEN_HEIGHT - self.card_h - 6
        self.card_start_x = 10

        self.player_widgets = []
        for idx, p in enumerate(players):
            x = self.card_start_x + idx * (self.card_w + self.card_gap)
            y = self.card_y
            self.player_widgets.append({
                "x": x,
                "y": y,
                "icon": _load_class_icon(p.element),
                "header": arcade.Text("", x + 42, y + 29, arcade.color.WHITE, 9, bold=True),
                "gold": arcade.Text("", x + self.card_w - 6, y + 29, arcade.color.GOLD, 9, anchor_x="right", bold=True),
                "hp_txt": arcade.Text("", x + 42, y + 17, arcade.color.WHITE, 8),
                "pot_txt": arcade.Text("", x + self.card_w - 6, y + 16, arcade.color.WHITE, 8, anchor_x="right", bold=True),
                "cd_txt": arcade.Text("", x + self.card_w - 6, y + 5, arcade.color.CYAN, 7, anchor_x="right", bold=True),
            })

        # Estado de sala y atajos (esquina inferior derecha, libre de puertas y barra de jefe)
        self.room_status_text = arcade.Text(
            "",
            SCREEN_WIDTH - 12,
            13,
            arcade.color.LIGHT_GRAY,
            9,
            anchor_x="right",
            bold=True,
        )

        # Minimapa en esquina superior derecha
        self.map_w = 136
        self.map_h = 108
        self.map_x = SCREEN_WIDTH - self.map_w - 10
        self.map_y = SCREEN_HEIGHT - self.map_h - 6
        self.map_title = arcade.Text(
            "MAPA",
            self.map_x + self.map_w / 2,
            self.map_y + self.map_h - 14,
            arcade.color.GOLD,
            9,
            anchor_x="center",
            bold=True,
        )

    def draw(self, players: arcade.SpriteList, dungeon, enemy_count: int):
        self._draw_player_cards(players)
        self._draw_minimap(dungeon)
        self._draw_status_pill(dungeon, dungeon.current_room, enemy_count)

    def _draw_player_cards(self, players: arcade.SpriteList):
        for idx, p in enumerate(players):
            if idx >= len(self.player_widgets):
                break
            w = self.player_widgets[idx]
            x, y = w["x"], w["y"]

            bg = (22, 18, 32, 220) if p.is_alive else (42, 18, 22, 220)
            border = p.spell_color if p.is_alive else arcade.color.DARK_RED
            arcade.draw_lbwh_rectangle_filled(x, y, self.card_w, self.card_h, bg)
            arcade.draw_lbwh_rectangle_outline(x, y, self.card_w, self.card_h, border, 1.5)

            # Ícono chibi del personaje
            icon_box_x = x + 4
            icon_box_y = y + 4
            arcade.draw_lbwh_rectangle_filled(icon_box_x, icon_box_y, 34, 36, (36, 32, 48, 230))
            if w["icon"] is not None:
                arcade.draw_texture_rect(w["icon"], arcade.LBWH(icon_box_x + 1, icon_box_y + 2, 32, 32))
            else:
                arcade.draw_lbwh_rectangle_filled(icon_box_x + 7, icon_box_y + 8, 20, 20, p.spell_color)

            # Encabezado y oro
            state_tag = "" if p.is_alive else " CAÍDO"
            w["header"].text = f"P{p.player_id} {p.element[:3].upper()}{state_tag}"
            w["header"].color = arcade.color.WHITE if p.is_alive else arcade.color.INDIAN_RED
            w["header"].draw()

            w["gold"].text = f"{p.gold}g"
            w["gold"].draw()

            # Barra de HP + indicador de pociones a la derecha
            bar_x = x + 42
            bar_w = self.card_w - 48
            hp_bar_w = bar_w - 30
            hp_y = y + 16
            hp_h = 8
            hp_ratio = max(0.0, min(1.0, p.hp / max(1, p.max_hp)))
            arcade.draw_lbwh_rectangle_filled(bar_x, hp_y, hp_bar_w, hp_h, (60, 20, 28, 255))
            if hp_ratio > 0:
                hp_col = arcade.color.GOLD if getattr(p, "is_shield_blocking", False) else (
                    arcade.color.LIME_GREEN if hp_ratio > 0.5 else (
                        arcade.color.GOLD if hp_ratio > 0.25 else arcade.color.RED_ORANGE
                    )
                )
                arcade.draw_lbwh_rectangle_filled(bar_x, hp_y, hp_bar_w * hp_ratio, hp_h, hp_col)

            w["hp_txt"].text = f"{p.hp}/{p.max_hp}"
            w["hp_txt"].x = bar_x + 3
            w["hp_txt"].y = hp_y + 1
            w["hp_txt"].draw()

            # Mini-frasco de poción + cantidad (0..3) junto a la barra de vida
            flask_x = bar_x + hp_bar_w + 8
            flask_y = hp_y + 4
            has_pot = p.potions > 0
            arcade.draw_circle_filled(flask_x, flask_y, 3.8, arcade.color.CRIMSON if has_pot else (75, 65, 80, 220))
            arcade.draw_lbwh_rectangle_filled(flask_x - 1.5, flask_y + 3.0, 3.0, 2.2, arcade.color.LIGHT_GRAY)
            w["pot_txt"].text = f"x{p.potions}"
            w["pot_txt"].color = arcade.color.SALMON if has_pot else arcade.color.GRAY
            w["pot_txt"].draw()

            # Barra de cooldown de habilidad especial
            cd_y = y + 5
            cd_h = 6
            cd_w = bar_w - 36
            cd_dur = max(0.01, p.special_cooldown_duration)
            cd_ready = p.special_timer <= 0
            cd_ratio = 1.0 if cd_ready else max(0.0, 1.0 - (p.special_timer / cd_dur))
            arcade.draw_lbwh_rectangle_filled(bar_x, cd_y, cd_w, cd_h, (30, 32, 48, 255))
            cd_col = arcade.color.GOLD if cd_ready else arcade.color.DEEP_SKY_BLUE
            arcade.draw_lbwh_rectangle_filled(bar_x, cd_y, cd_w * cd_ratio, cd_h, cd_col)

            w["cd_txt"].text = "ESP OK" if cd_ready else f"{p.special_timer:.1f}s"
            w["cd_txt"].color = arcade.color.GOLD if cd_ready else arcade.color.LIGHT_GRAY
            w["cd_txt"].draw()

    def _draw_minimap(self, dungeon):
        mx, my, mw, mh = self.map_x, self.map_y, self.map_w, self.map_h
        arcade.draw_lbwh_rectangle_filled(mx, my, mw, mh, (16, 14, 24, 215))
        arcade.draw_lbwh_rectangle_outline(mx, my, mw, mh, (110, 100, 140, 220), 1.5)
        self.map_title.text = f"MAPA · NV {dungeon.stage}"
        self.map_title.draw()

        rooms = dungeon.rooms
        if not rooms:
            return

        # Salas visibles: visitadas + adyacentes inmediatas a alguna visitada
        visible_coords = set()
        deltas = [(0, 1), (0, -1), (1, 0), (-1, 0)]
        for coords, r in rooms.items():
            if r.visited:
                visible_coords.add(coords)
                for dx, dy in deltas:
                    adj = (coords[0] + dx, coords[1] + dy)
                    if adj in rooms:
                        visible_coords.add(adj)

        xs = [c[0] for c in rooms]
        ys = [c[1] for c in rooms]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)

        cell_w = 24
        cell_h = 16
        gap_x = 8
        gap_y = 6
        grid_w = (max_x - min_x + 1) * cell_w + (max_x - min_x) * gap_x
        grid_h = (max_y - min_y + 1) * cell_h + (max_y - min_y) * gap_y

        origin_x = mx + (mw - grid_w) / 2
        origin_y = my + (mh - 16 - grid_h) / 2 + 2

        def room_rect(coords):
            cx = origin_x + (coords[0] - min_x) * (cell_w + gap_x)
            cy = origin_y + (coords[1] - min_y) * (cell_h + gap_y)
            return cx, cy, cell_w, cell_h

        # Dibujar conectores entre salas visibles
        for coords in visible_coords:
            rx, ry, rw, rh = room_rect(coords)
            for dx, dy in ((1, 0), (0, 1)):
                nb = (coords[0] + dx, coords[1] + dy)
                if nb in visible_coords:
                    nx, ny, nw, nh = room_rect(nb)
                    arcade.draw_line(
                        rx + rw / 2,
                        ry + rh / 2,
                        nx + nw / 2,
                        ny + nh / 2,
                        (120, 115, 145, 200),
                        2,
                    )

        # Dibujar cada sala
        for coords in visible_coords:
            r = rooms[coords]
            rx, ry, rw, rh = room_rect(coords)
            is_current = coords == dungeon.current_coords

            if not r.visited:
                fill = (46, 44, 58, 200)
                border = (95, 92, 115, 220)
            elif r.is_boss_room:
                fill = (130, 32, 42, 235)
                border = arcade.color.GOLD
            elif r.shopkeeper is not None:
                fill = (42, 86, 130, 235)
                border = arcade.color.CYAN
            elif r.trap_configs:
                fill = (128, 76, 30, 235)
                border = arcade.color.ORANGE
            elif r.cleared:
                fill = (44, 96, 68, 235)
                border = arcade.color.LIME_GREEN
            else:
                fill = (108, 42, 54, 235)
                border = arcade.color.RED_ORANGE

            arcade.draw_lbwh_rectangle_filled(rx, ry, rw, rh, fill)
            arcade.draw_lbwh_rectangle_outline(
                rx,
                ry,
                rw,
                rh,
                arcade.color.WHITE if is_current else border,
                2.5 if is_current else 1.2,
            )

            # Marcador de cofre sin abrir (punto dorado)
            if r.visited and r.chest is not None and not r.chest.is_opened:
                arcade.draw_circle_filled(rx + rw - 5, ry + rh - 5, 2.8, arcade.color.GOLD)
            # Marcador de jugador actual (punto blanco)
            if is_current:
                arcade.draw_circle_filled(rx + rw / 2, ry + rh / 2, 3.0, arcade.color.WHITE)

    def _draw_status_pill(self, dungeon, room, enemy_count: int):
        if room.is_boss_room:
            status = "JEFE FINAL"
        elif room.shopkeeper is not None:
            status = "SALA SEGURA (TIENDA)"
        elif room.trap_configs:
            status = "TRAMPAS"
        elif room.cleared:
            status = "LIMPIA"
        else:
            status = f"Enemigos: {enemy_count}"

        audio_txt = "OFF" if audio.muted else "ON"
        self.room_status_text.text = f"Nv{dungeon.stage} {room.coords} · {status} | ESC · M:{audio_txt}"

        pill_w = min(285, max(220, len(self.room_status_text.text) * 5.6))
        arcade.draw_lbwh_rectangle_filled(SCREEN_WIDTH - pill_w - 6, 7, pill_w, 21, (16, 14, 24, 195))
        self.room_status_text.draw()


class StageWelcomeOverlay:
    """Cartel temático de bienvenida a cada nivel de la Tumba de Tabula."""

    def __init__(self):
        self.timer = 0.0
        self.duration = 4.2
        self.title_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT * 0.64,
            arcade.color.GOLD,
            17,
            anchor_x="center",
            bold=True,
        )
        self.phrase_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT * 0.58,
            arcade.color.WHITE,
            11,
            anchor_x="center",
        )

    def show(self, stage: int, duration: float = 4.2):
        title, phrase = get_stage_intro(stage)
        self.title_label.text = title
        self.phrase_label.text = phrase
        self.duration = duration
        self.timer = duration

    def update(self, delta_time: float):
        if self.timer > 0:
            self.timer = max(0.0, self.timer - delta_time)

    def draw(self):
        if self.timer <= 0:
            return
        alpha_ratio = min(1.0, self.timer / 0.9)
        bg_alpha = int(205 * alpha_ratio)
        txt_alpha = int(255 * alpha_ratio)

        box_w = 740
        box_h = 74
        left = SCREEN_WIDTH / 2 - box_w / 2
        bottom = SCREEN_HEIGHT * 0.55

        arcade.draw_lbwh_rectangle_filled(left, bottom, box_w, box_h, (18, 14, 28, bg_alpha))
        arcade.draw_lbwh_rectangle_outline(left, bottom, box_w, box_h, (240, 196, 68, txt_alpha), 2)

        self.title_label.color = (255, 215, 0, txt_alpha)
        self.phrase_label.color = (240, 236, 250, txt_alpha)
        self.title_label.draw()
        self.phrase_label.draw()
