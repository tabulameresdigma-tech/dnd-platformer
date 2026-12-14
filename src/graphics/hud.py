import os
import arcade
from src.audio import audio
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, get_stage_intro, get_stage_boss_info
from src.controls import controls
from src.entities.relics import RELIC_CATALOG, get_relic_texture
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
                "relic_txt": arcade.Text("", x + 24, y - 15, arcade.color.GOLD, 7, bold=True),
                "relic_cd": arcade.Text("", x + self.card_w - 6, y - 15, arcade.color.CYAN, 7, anchor_x="right", bold=True),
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

        # Minimapa en esquina superior derecha (ampliado y auto-escalable para calabozos de 12–18 salas)
        self.map_w = 160
        self.map_h = 122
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

            # Franja compacta de Reliquia Activa + Pasivas justo debajo de la tarjeta
            ar_id = getattr(p, "active_relic_id", None)
            passives = getattr(p, "passive_relics", None) or []
            if ar_id or passives:
                ry = y - 22
                rh = 20
                arcade.draw_lbwh_rectangle_filled(x, ry, self.card_w, rh, (18, 15, 28, 215))
                arcade.draw_lbwh_rectangle_outline(x, ry, self.card_w, rh, (105, 95, 138, 200), 1.0)
                if ar_id and ar_id in RELIC_CATALOG:
                    rcfg = RELIC_CATALOG[ar_id]
                    rtex = get_relic_texture(ar_id)
                    arcade.draw_texture_rect(rtex, arcade.LBWH(x + 3, ry + 1, 18, 18))
                    r_timer = getattr(p, "active_relic_timer", 0.0)
                    r_cd = max(0.01, getattr(p, "active_relic_cooldown", 4.0))
                    r_ready = r_timer <= 0.0
                    key_lbl = controls.get_label("relic_p1" if p.player_id == 1 else "relic_p2")
                    # Barra de fondo de cooldown
                    r_ratio = 1.0 if r_ready else max(0.0, 1.0 - r_timer / r_cd)
                    arcade.draw_lbwh_rectangle_filled(x + 23, ry + 2, 74 * r_ratio, 3, rcfg["color"] if r_ready else arcade.color.DEEP_SKY_BLUE)
                    w["relic_txt"].text = f"[{key_lbl}] {rcfg['short']}"
                    w["relic_txt"].color = rcfg["color"] if r_ready else arcade.color.LIGHT_GRAY
                    w["relic_txt"].y = ry + 7
                    w["relic_txt"].draw()
                    if not passives:
                        w["relic_cd"].text = "LISTO" if r_ready else f"{r_timer:.1f}s"
                        w["relic_cd"].color = arcade.color.GOLD if r_ready else arcade.color.LIGHT_GRAY
                        w["relic_cd"].y = ry + 7
                        w["relic_cd"].draw()
                else:
                    w["relic_txt"].text = "Pasivas:"
                    w["relic_txt"].color = arcade.color.LIGHT_GRAY
                    w["relic_txt"].y = ry + 6
                    w["relic_txt"].draw()

                # Mini-íconos de reliquias pasivas a la derecha (hasta 4 visibles)
                for pidx, pid in enumerate(passives[:4]):
                    if pid in RELIC_CATALOG:
                        ptex = get_relic_texture(pid)
                        px = x + self.card_w - 19 - pidx * 17
                        arcade.draw_texture_rect(ptex, arcade.LBWH(px, ry + 2, 16, 16))

    def _draw_minimap(self, dungeon):
        mx, my, mw, mh = self.map_x, self.map_y, self.map_w, self.map_h
        arcade.draw_lbwh_rectangle_filled(mx, my, mw, mh, (16, 14, 24, 215))
        arcade.draw_lbwh_rectangle_outline(mx, my, mw, mh, (110, 100, 140, 220), 1.5)
        if getattr(dungeon, "is_labyrinth", False):
            self.map_title.text = "LABERINTO OLVIDO"
        else:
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

        xs = [c[0] for c in visible_coords]
        ys = [c[1] for c in visible_coords]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)

        span_x = max(1, max_x - min_x + 1)
        span_y = max(1, max_y - min_y + 1)

        avail_w = mw - 14
        avail_h = mh - 24
        gap_x = 5 if span_x <= 5 else 3
        gap_y = 4 if span_y <= 5 else 2.5
        cell_w = min(22.0, max(9.0, (avail_w - (span_x - 1) * gap_x) / span_x))
        cell_h = min(15.0, max(7.0, (avail_h - (span_y - 1) * gap_y) / span_y))
        grid_w = span_x * cell_w + (span_x - 1) * gap_x
        grid_h = span_y * cell_h + (span_y - 1) * gap_y

        origin_x = mx + (mw - grid_w) / 2
        origin_y = my + (mh - 18 - grid_h) / 2 + 3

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

            rtype = getattr(r, "room_type", "normal")
            if not r.visited:
                fill = (46, 44, 58, 200)
                border = (95, 92, 115, 220)
            elif r.is_boss_room:
                binfo = get_stage_boss_info(dungeon.stage)
                dc = binfo["door_color"]
                da = binfo["door_accent"]
                fill = (dc[0], dc[1], dc[2], 235)
                border = da
            elif rtype == "treasure":
                fill = (165, 128, 28, 240)
                border = arcade.color.GOLD
            elif rtype == "miniboss":
                fill = (124, 34, 118, 240)
                border = (255, 165, 235)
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
        rtype = getattr(room, "room_type", "normal")
        if room.is_boss_room:
            status = "JEFE FINAL"
        elif rtype == "treasure":
            status = "CÁMARA DEL TESORO"
        elif rtype == "miniboss":
            status = "MINI-BOSS (LIMPIA)" if room.cleared else f"MINI-BOSS · Enemigos: {enemy_count}"
        elif room.shopkeeper is not None:
            status = "SALA SEGURA (TIENDA)"
        elif room.trap_configs:
            status = "TRAMPAS"
        elif room.cleared:
            status = "LIMPIA"
        else:
            status = f"Enemigos: {enemy_count}"

        if getattr(dungeon, "is_labyrinth", False):
            col_n = getattr(dungeon, "souls_collected", 0)
            tot_n = getattr(dungeon, "total_souls", 4)
            audio_txt = "OFF" if audio.muted else "ON"
            self.room_status_text.text = f"OLVIDO · Almas {col_n}/{tot_n} · {status} | ESC · M:{audio_txt}"
        else:
            audio_txt = "OFF" if audio.muted else "ON"
            self.room_status_text.text = f"Nv{dungeon.stage} {room.coords} · {status} | ESC · M:{audio_txt}"

        pill_w = min(325, max(220, len(self.room_status_text.text) * 5.6))
        arcade.draw_lbwh_rectangle_filled(SCREEN_WIDTH - pill_w - 6, 7, pill_w, 21, (16, 14, 24, 195))
        self.room_status_text.draw()


class StageWelcomeOverlay:
    """Cartel temático de presentación al iniciar cada Stage; espera a que el jugador pulse E para continuar."""

    def __init__(self):
        self.is_active = False
        self.elapsed = 0.0
        self.auto_dismiss_after: float | None = None
        self.accent_color = (240, 196, 68)
        self.bg_tint = (22, 16, 36)

        self.kicker_label = arcade.Text(
            "PRESENTACIÓN DEL STAGE",
            SCREEN_WIDTH / 2,
            0,
            arcade.color.LIGHT_GRAY,
            9,
            anchor_x="center",
            bold=True,
        )
        self.title_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            0,
            arcade.color.GOLD,
            15,
            anchor_x="center",
            bold=True,
        )
        self.astro_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            0,
            arcade.color.WHITE,
            11,
            width=760,
            multiline=True,
            align="center",
            anchor_x="center",
            anchor_y="top",
        )
        self.philosophy_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            0,
            arcade.color.LIGHT_GRAY,
            10,
            anchor_x="center",
            italic=True,
        )
        self.continue_label = arcade.Text(
            "Presiona [E] para comenzar",
            SCREEN_WIDTH / 2,
            0,
            arcade.color.GOLD,
            11,
            anchor_x="center",
            bold=True,
        )

    def show(self, stage: int, auto_dismiss_after: float | None = None):
        info = get_stage_boss_info(stage)
        title, astro_line = get_stage_intro(stage)
        self.title_label.text = title
        self.astro_label.text = astro_line
        self.philosophy_label.text = f"• Prueba filosófica: {info['philosophy']}"
        self.accent_color = tuple(info["door_accent"])
        dc = info["door_color"]
        self.bg_tint = (max(14, dc[0] // 4), max(12, dc[1] // 4), max(20, dc[2] // 4))
        self.is_active = True
        self.elapsed = 0.0
        self.auto_dismiss_after = auto_dismiss_after

    def dismiss(self):
        self.is_active = False

    def update(self, delta_time: float):
        if not self.is_active:
            return
        self.elapsed += delta_time
        if self.auto_dismiss_after is not None and self.elapsed >= self.auto_dismiss_after:
            self.is_active = False

    def draw(self):
        if not self.is_active:
            return
        ar, ag, ab = self.accent_color
        br, bg, bb = self.bg_tint

        # Fondo sutilmente atenuado para facilitar lectura sin prisa
        arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (8, 6, 14, 145))

        box_w = 824
        box_h = 178
        left = SCREEN_WIDTH / 2 - box_w / 2
        bottom = SCREEN_HEIGHT / 2 - box_h / 2 + 12

        arcade.draw_lbwh_rectangle_filled(left, bottom, box_w, box_h, (br, bg, bb, 242))
        arcade.draw_lbwh_rectangle_outline(left, bottom, box_w, box_h, (ar, ag, ab, 255), 2.5)
        arcade.draw_lbwh_rectangle_outline(left + 5, bottom + 5, box_w - 10, box_h - 10, (ar, ag, ab, 95), 1)

        arcade.draw_line(
            left + 28,
            bottom + box_h - 58,
            left + box_w - 28,
            bottom + box_h - 58,
            (ar, ag, ab, 150),
            1.2,
        )
        arcade.draw_line(
            left + 28,
            bottom + 38,
            left + box_w - 28,
            bottom + 38,
            (ar, ag, ab, 110),
            1.0,
        )

        self.kicker_label.y = bottom + box_h - 22
        self.title_label.y = bottom + box_h - 46
        self.astro_label.y = bottom + box_h - 70
        self.philosophy_label.y = bottom + 50
        self.continue_label.y = bottom + 14

        self.title_label.color = (ar, ag, ab, 255)
        self.astro_label.color = (242, 240, 252, 255)
        self.philosophy_label.color = (205, 212, 232, 255)

        # Pulso suave en el aviso de "Presiona [E] para comenzar"
        pulse = int(175 + 80 * abs(((self.elapsed * 1.4) % 2.0) - 1.0))
        self.continue_label.color = (ar, ag, ab, pulse)

        self.kicker_label.draw()
        self.title_label.draw()
        self.astro_label.draw()
        self.philosophy_label.draw()
        self.continue_label.draw()


class LorePlaqueOverlay:
    """Modal interactivo que muestra la historia del jefe y su prueba filosófica antes de entrar."""

    def __init__(self):
        self.is_open = False
        self.stage = 1
        self.accent_color = (240, 196, 68)
        self.bg_tint = (20, 16, 32)

        box_w = 740
        box_h = 372
        self.left = (SCREEN_WIDTH - box_w) / 2
        self.bottom = (SCREEN_HEIGHT - box_h) / 2
        self.box_w = box_w
        self.box_h = box_h

        self.kicker_label = arcade.Text(
            "PLACA DEL GUARDIÁN",
            SCREEN_WIDTH / 2,
            self.bottom + box_h - 28,
            arcade.color.LIGHT_GRAY,
            9,
            anchor_x="center",
            bold=True,
        )
        self.title_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            self.bottom + box_h - 52,
            arcade.color.GOLD,
            15,
            anchor_x="center",
            bold=True,
        )
        self.astro_label = arcade.Text(
            "",
            self.left + 28,
            self.bottom + box_h - 68,
            arcade.color.CYAN,
            10,
            width=box_w - 56,
            multiline=True,
            anchor_y="top",
            bold=True,
        )
        self.history_header = arcade.Text(
            "• Historia del nombre:",
            self.left + 28,
            self.bottom + box_h - 118,
            arcade.color.GOLD,
            11,
            anchor_y="top",
            bold=True,
        )
        self.history_body = arcade.Text(
            "",
            self.left + 36,
            self.bottom + box_h - 140,
            arcade.color.WHITE,
            10,
            width=box_w - 72,
            multiline=True,
            anchor_y="top",
        )
        self.trial_header = arcade.Text(
            "• La prueba filosófica:",
            self.left + 28,
            self.bottom + 148,
            arcade.color.GOLD,
            11,
            anchor_y="top",
            bold=True,
        )
        self.trial_body = arcade.Text(
            "",
            self.left + 36,
            self.bottom + 126,
            arcade.color.WHITE,
            10,
            width=box_w - 72,
            multiline=True,
            anchor_y="top",
        )
        self.hint_label = arcade.Text(
            "[E / ESC / Click] Cerrar placa y continuar",
            SCREEN_WIDTH / 2,
            self.bottom + 18,
            arcade.color.LIGHT_GRAY,
            10,
            anchor_x="center",
            bold=True,
        )

    def open_for_stage(self, stage: int):
        info = get_stage_boss_info(stage)
        self.stage = stage
        self.is_open = True
        self.accent_color = tuple(info["door_accent"])
        dc = info["door_color"]
        self.bg_tint = (max(16, dc[0] // 4), max(14, dc[1] // 4), max(24, dc[2] // 4))

        self.title_label.text = f"Stage {info['stage']} ({info['stage_name']}) — {info['boss_title']}"
        self.title_label.color = self.accent_color
        self.astro_label.text = f"• Astro: {info['astro']}"
        self.history_header.color = self.accent_color
        self.history_body.text = info["history"]
        self.trial_header.text = f"• La prueba filosófica ({info['philosophy']}):"
        self.trial_header.color = self.accent_color
        self.trial_body.text = info["trial"]

    def close(self):
        self.is_open = False

    def draw(self):
        if not self.is_open:
            return
        # Oscurecer el fondo ligeramente
        arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (8, 6, 14, 165))

        ar, ag, ab = self.accent_color
        br, bg, bb = self.bg_tint
        arcade.draw_lbwh_rectangle_filled(self.left, self.bottom, self.box_w, self.box_h, (br, bg, bb, 245))
        arcade.draw_lbwh_rectangle_outline(self.left, self.bottom, self.box_w, self.box_h, (ar, ag, ab, 255), 3)
        arcade.draw_lbwh_rectangle_outline(
            self.left + 6,
            self.bottom + 6,
            self.box_w - 12,
            self.box_h - 12,
            (ar, ag, ab, 115),
            1,
        )

        # Separador superior
        arcade.draw_line(
            self.left + 24,
            self.bottom + self.box_h - 104,
            self.left + self.box_w - 24,
            self.bottom + self.box_h - 104,
            (ar, ag, ab, 160),
            1.5,
        )
        # Separador inferior
        arcade.draw_line(
            self.left + 24,
            self.bottom + 42,
            self.left + self.box_w - 24,
            self.bottom + 42,
            (ar, ag, ab, 120),
            1.2,
        )

        self.kicker_label.draw()
        self.title_label.draw()
        self.astro_label.draw()
        self.history_header.draw()
        self.history_body.draw()
        self.trial_header.draw()
        self.trial_body.draw()
        self.hint_label.draw()


class MnemosielDialogueOverlay:
    """Diálogo interactivo multi-página donde Mnemosiel narra su historia, su lealtad y la misión de las Almas."""

    def __init__(self):
        self.is_open = False
        self.pages: list[tuple[str, str]] = []
        self.page_idx = 0
        self.on_complete_action: str | None = None  # "activate_quest" | "unlock_orbs" | None

        box_w = 760
        box_h = 330
        self.left = (SCREEN_WIDTH - box_w) / 2
        self.bottom = (SCREEN_HEIGHT - box_h) / 2
        self.box_w = box_w
        self.box_h = box_h

        self.kicker_label = arcade.Text(
            "ASTRO: LUZ FÓSIL  ·  FILOSOFÍA: ANÁMNESIS (PLATÓN)",
            SCREEN_WIDTH / 2,
            self.bottom + box_h - 26,
            (150, 220, 255),
            9,
            anchor_x="center",
            bold=True,
        )
        self.title_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            self.bottom + box_h - 52,
            arcade.color.GOLD,
            15,
            anchor_x="center",
            bold=True,
        )
        self.body_label = arcade.Text(
            "",
            self.left + 36,
            self.bottom + box_h - 86,
            arcade.color.WHITE,
            11,
            width=box_w - 72,
            multiline=True,
            anchor_y="top",
        )
        self.hint_label = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            self.bottom + 20,
            arcade.color.GOLD,
            10,
            anchor_x="center",
            bold=True,
        )

    def open_pages(self, pages: list[tuple[str, str]], on_complete_action: str | None = None):
        if not pages:
            return
        self.pages = list(pages)
        self.page_idx = 0
        self.on_complete_action = on_complete_action
        self.is_open = True
        self._sync_labels()

    def _sync_labels(self):
        title, body = self.pages[self.page_idx]
        self.title_label.text = title
        self.body_label.text = body
        back_hint = "[A / ← / Click Der] Anterior   ·   " if self.page_idx > 0 else ""
        if self.page_idx < len(self.pages) - 1:
            self.hint_label.text = f"{back_hint}[E / D / → / ENTER] Siguiente ({self.page_idx + 1}/{len(self.pages)})   ·   [ESC] Cerrar"
        else:
            self.hint_label.text = f"{back_hint}[E / ENTER / Click] Aceptar y cerrar"

    def prev_page(self):
        """Regresa a la página anterior del diálogo si no estamos en la primera."""
        if not self.is_open or self.page_idx <= 0:
            return
        self.page_idx -= 1
        self._sync_labels()

    def advance(self) -> str | None:
        """Avanza una página; si era la última, cierra y devuelve on_complete_action."""
        if not self.is_open:
            return None
        if self.page_idx < len(self.pages) - 1:
            self.page_idx += 1
            self._sync_labels()
            return None
        action = self.on_complete_action
        self.is_open = False
        self.on_complete_action = None
        return action

    def close_immediate(self) -> str | None:
        """Cierra de inmediato (ESC) ejecutando igual la acción si corresponde para no bloquear progreso."""
        if not self.is_open:
            return None
        action = self.on_complete_action
        self.is_open = False
        self.on_complete_action = None
        return action

    def draw(self):
        if not self.is_open:
            return
        arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (8, 8, 18, 175))
        arcade.draw_lbwh_rectangle_filled(self.left, self.bottom, self.box_w, self.box_h, (18, 22, 38, 246))
        arcade.draw_lbwh_rectangle_outline(self.left, self.bottom, self.box_w, self.box_h, (145, 215, 255, 255), 3)
        arcade.draw_lbwh_rectangle_outline(self.left + 6, self.bottom + 6, self.box_w - 12, self.box_h - 12, (245, 210, 105, 130), 1.2)
        arcade.draw_line(self.left + 28, self.bottom + self.box_h - 72, self.left + self.box_w - 28, self.bottom + self.box_h - 72, (145, 215, 255, 160), 1.4)
        arcade.draw_line(self.left + 28, self.bottom + 44, self.left + self.box_w - 28, self.bottom + 44, (245, 210, 105, 120), 1.2)

        self.kicker_label.draw()
        self.title_label.draw()
        self.body_label.draw()
        self.hint_label.draw()
