import arcade
from src.audio import audio
from src.config import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    SHOP_UPGRADES,
    CONTROLLER_DEADZONE,
    MAX_POTIONS,
    MAX_POTIONS_PER_STAGE,
)


class ShopView(arcade.View):
    """Tienda de mejoras donde cada jugador invierte el oro ganado en los cofres."""

    def __init__(self, game_view, initial_player_idx: int = 0):
        super().__init__()
        self.game_view = game_view
        self.players = list(game_view.player_list)
        self.selected_player_idx = max(0, min(initial_player_idx, len(self.players) - 1))
        self.selected_item_idx = 0

        self.feedback_msg = ""
        self.feedback_color = arcade.color.GOLD
        self.feedback_timer = 0.0
        self.pad_cooldown = 0.25

        # Textos precreados (evita draw_text en on_draw)
        self.title_text = arcade.Text(
            "TIENDA DEL MERCADER — MEJORAS DE EQUIPO",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 46,
            arcade.color.GOLD,
            20,
            anchor_x="center",
            bold=True,
        )
        self.stats_text = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 124,
            arcade.color.LIGHT_GRAY,
            12,
            anchor_x="center",
        )
        self.feedback_text = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            62,
            arcade.color.GOLD,
            13,
            anchor_x="center",
            bold=True,
        )
        self.controls_text = arcade.Text(
            "[A/D o TAB] Cambiar Jugador  |  [W/S o Flechas] Elegir Mejora  |  [ENTER/E/Click] Comprar  |  [ESC] Volver",
            SCREEN_WIDTH / 2,
            26,
            arcade.color.LIGHT_GRAY,
            11,
            anchor_x="center",
        )

        # Tabs de jugadores
        self.tab_rects = []
        self.tab_texts = []
        tab_w = 190
        tab_h = 34
        gap = 14
        total_w = len(self.players) * tab_w + max(0, len(self.players) - 1) * gap
        start_x = (SCREEN_WIDTH - total_w) / 2
        tab_y = SCREEN_HEIGHT - 96

        for i, p in enumerate(self.players):
            rx = start_x + i * (tab_w + gap)
            self.tab_rects.append((rx, tab_y, tab_w, tab_h))
            self.tab_texts.append(
                arcade.Text(
                    "",
                    rx + tab_w / 2,
                    tab_y + 10,
                    arcade.color.WHITE,
                    11,
                    anchor_x="center",
                    bold=True,
                )
            )

        # Filas de mejoras
        self.item_rects = []
        self.item_texts = []
        row_w = 740
        row_h = 48
        row_gap = 10
        row_x = (SCREEN_WIDTH - row_w) / 2
        top_y = SCREEN_HEIGHT - 190

        for idx, up in enumerate(SHOP_UPGRADES):
            ry = top_y - idx * (row_h + row_gap)
            self.item_rects.append((row_x, ry, row_w, row_h))
            self.item_texts.append({
                "name": arcade.Text(up["name"], row_x + 18, ry + 25, arcade.color.WHITE, 13, bold=True),
                "desc": arcade.Text(up["desc"], row_x + 18, ry + 8, arcade.color.LIGHT_GRAY, 10),
                "level": arcade.Text("", row_x + row_w - 190, ry + 16, arcade.color.CYAN, 12, anchor_x="center", bold=True),
                "cost": arcade.Text("", row_x + row_w - 72, ry + 16, arcade.color.GOLD, 13, anchor_x="center", bold=True),
            })

    @property
    def active_player(self):
        return self.players[self.selected_player_idx]

    def on_show_view(self):
        self.window.background_color = (24, 20, 34)

    def _set_feedback(self, msg: str, ok: bool):
        self.feedback_msg = msg
        self.feedback_color = arcade.color.LIME_GREEN if ok else arcade.color.ORANGE_RED
        self.feedback_timer = 2.4

    def _buy_selected(self):
        up = SHOP_UPGRADES[self.selected_item_idx]
        ok, msg = self.active_player.buy_upgrade(up, all_players=self.players)
        if ok:
            audio.play_sfx("shop_buy")
        self._set_feedback(msg, ok)

    def _close_shop(self):
        self.window.show_view(self.game_view)

    def on_draw(self):
        self.clear()
        self.title_text.draw()

        # Dibujar tabs de jugadores
        for i, p in enumerate(self.players):
            rx, ry, rw, rh = self.tab_rects[i]
            is_sel = i == self.selected_player_idx
            bg = (68, 56, 94) if is_sel else (38, 34, 52)
            border = arcade.color.GOLD if is_sel else arcade.color.DIM_GRAY
            arcade.draw_lbwh_rectangle_filled(rx, ry, rw, rh, bg)
            arcade.draw_lbwh_rectangle_outline(rx, ry, rw, rh, border, 2 if is_sel else 1)

            status = "" if p.is_alive else " [CAÍDO]"
            self.tab_texts[i].text = f"P{p.player_id} {p.element[:3].upper()}{status} — {p.gold}g"
            self.tab_texts[i].color = arcade.color.GOLD if is_sel else arcade.color.LIGHT_GRAY
            self.tab_texts[i].draw()

        # Stats del jugador seleccionado
        ap = self.active_player
        self.stats_text.text = (
            f"Jugador {ap.player_id} ({ap.element.upper()})  |  "
            f"HP: {ap.hp}/{ap.max_hp}  |  DMG: {ap.damage}  |  "
            f"VEL: {ap.move_speed:.1f}  |  Pociones: {ap.potions}/{MAX_POTIONS}  |  "
            f"Oro: {ap.gold}"
        )
        self.stats_text.draw()

        # Dibujar mejoras
        for idx, up in enumerate(SHOP_UPGRADES):
            rx, ry, rw, rh = self.item_rects[idx]
            is_sel = idx == self.selected_item_idx
            cost = ap.get_upgrade_cost(up)
            affordable = cost is not None and ap.gold >= cost

            bg = (58, 50, 82) if is_sel else (34, 30, 46)
            border = arcade.color.GOLD if is_sel else (arcade.color.DARK_SLATE_GRAY if affordable else (55, 50, 65))
            arcade.draw_lbwh_rectangle_filled(rx, ry, rw, rh, bg)
            arcade.draw_lbwh_rectangle_outline(rx, ry, rw, rh, border, 2 if is_sel else 1)

            texts = self.item_texts[idx]
            texts["name"].color = arcade.color.WHITE if affordable or cost is None else arcade.color.GRAY
            texts["name"].draw()
            texts["desc"].draw()

            if up["id"] == "heal":
                texts["level"].text = f"Inv {ap.potions}/{MAX_POTIONS} · Nv {ap.potions_bought_this_stage}/{MAX_POTIONS_PER_STAGE}"
                texts["level"].color = arcade.color.ORANGE_RED if cost is None else arcade.color.SPRING_GREEN
            elif up.get("repeatable", False):
                texts["level"].text = "Consumible"
                texts["level"].color = arcade.color.SPRING_GREEN
            else:
                lvl = ap.get_upgrade_level(up["id"])
                max_lvl = len(up["costs"])
                texts["level"].text = "MÁX" if lvl >= max_lvl else f"Nv {lvl}/{max_lvl}"
                texts["level"].color = arcade.color.LIME_GREEN if lvl >= max_lvl else arcade.color.CYAN
            texts["level"].draw()

            if cost is None:
                if up["id"] == "heal":
                    texts["cost"].text = "LLENO" if ap.potions >= MAX_POTIONS else "LÍMITE"
                    texts["cost"].color = arcade.color.ORANGE_RED
                else:
                    texts["cost"].text = "LISTO"
                    texts["cost"].color = arcade.color.LIME_GREEN
            else:
                texts["cost"].text = f"{cost} oro"
                texts["cost"].color = arcade.color.GOLD if affordable else arcade.color.INDIAN_RED
            texts["cost"].draw()

        if self.feedback_timer > 0 and self.feedback_msg:
            self.feedback_text.text = self.feedback_msg
            self.feedback_text.color = self.feedback_color
            self.feedback_text.draw()

        self.controls_text.draw()

    def on_update(self, delta_time: float):
        if self.feedback_timer > 0:
            self.feedback_timer = max(0.0, self.feedback_timer - delta_time)

        if self.pad_cooldown > 0:
            self.pad_cooldown = max(0.0, self.pad_cooldown - delta_time)
            return

        for ctrl in self.game_view.controllers:
            if not ctrl:
                continue
            if getattr(ctrl, "b", False):
                self._close_shop()
                return
            if getattr(ctrl, "a", False):
                self._buy_selected()
                self.pad_cooldown = 0.25
                return
            ly = -getattr(ctrl, "lefty", 0.0)
            lx = getattr(ctrl, "leftx", 0.0)
            if abs(ly) > CONTROLLER_DEADZONE:
                step = -1 if ly > 0 else 1
                self.selected_item_idx = (self.selected_item_idx + step) % len(SHOP_UPGRADES)
                self.pad_cooldown = 0.2
                return
            if abs(lx) > CONTROLLER_DEADZONE:
                step = 1 if lx > 0 else -1
                self.selected_player_idx = (self.selected_player_idx + step) % len(self.players)
                self.pad_cooldown = 0.22
                return

    def on_key_press(self, key, modifiers):
        if key == arcade.key.ESCAPE:
            self._close_shop()
        elif key in (arcade.key.W, arcade.key.UP):
            self.selected_item_idx = (self.selected_item_idx - 1) % len(SHOP_UPGRADES)
        elif key in (arcade.key.S, arcade.key.DOWN):
            self.selected_item_idx = (self.selected_item_idx + 1) % len(SHOP_UPGRADES)
        elif key in (arcade.key.A, arcade.key.LEFT):
            self.selected_player_idx = (self.selected_player_idx - 1) % len(self.players)
        elif key in (arcade.key.D, arcade.key.RIGHT, arcade.key.TAB):
            self.selected_player_idx = (self.selected_player_idx + 1) % len(self.players)
        elif key in (arcade.key.ENTER, arcade.key.SPACE, arcade.key.E):
            self._buy_selected()

    def on_mouse_press(self, x, y, button, modifiers):
        if button != arcade.MOUSE_BUTTON_LEFT:
            return

        for i, (rx, ry, rw, rh) in enumerate(self.tab_rects):
            if rx <= x <= rx + rw and ry <= y <= ry + rh:
                self.selected_player_idx = i
                return

        for idx, (rx, ry, rw, rh) in enumerate(self.item_rects):
            if rx <= x <= rx + rw and ry <= y <= ry + rh:
                self.selected_item_idx = idx
                self._buy_selected()
                return
