import arcade
from src.audio import audio
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, COLOR_FLOOR, CONTROLLER_DEADZONE
from src.net.client import GameClient
from src.net.protocol import DEFAULT_PORT
from src.net.server import GameServer


class MainMenuView(arcade.View):
    """Menú principal: Jugar Local, Crear Partida Online (Host) o Unirse Online (Cliente)."""

    def __init__(self, controllers: list):
        super().__init__()
        self.controllers = controllers
        self.selected_idx = 0
        self.pad_cooldown = 0.25
        self.error_msg = ""

        self.title_text = arcade.Text(
            "ANGEL DUNGEON",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 95,
            arcade.color.GOLD,
            34,
            anchor_x="center",
            bold=True,
        )
        self.subtitle_text = arcade.Text(
            "LA TUMBA DE TABULA  ·  Cooperativo Local & Online (1 - 4 Jugadores)",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 132,
            arcade.color.LIGHT_GRAY,
            13,
            anchor_x="center",
        )

        self.options = [
            "Jugar Local (1 - 4 jugadores en esta PC)",
            "Crear Partida Online (Host)",
            "Unirse a Partida Online (Cliente)",
            "Controles (Tecla de Reliquia y Acciones)",
            "Salir",
        ]

        btn_w = 430
        btn_h = 44
        gap = 12
        start_x = (SCREEN_WIDTH - btn_w) / 2
        top_y = SCREEN_HEIGHT - 216

        self.btn_rects = []
        self.btn_texts = []
        for idx, label in enumerate(self.options):
            by = top_y - idx * (btn_h + gap)
            self.btn_rects.append((start_x, by, btn_w, btn_h))
            self.btn_texts.append(
                arcade.Text(
                    label,
                    start_x + btn_w / 2,
                    by + 15,
                    arcade.color.WHITE,
                    14,
                    anchor_x="center",
                    bold=True,
                )
            )

        self.error_text = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            82,
            arcade.color.ORANGE_RED,
            12,
            anchor_x="center",
            bold=True,
        )
        self.hint_text = arcade.Text(
            "[W/S o Flechas] Elegir  |  [ENTER / Click / A] Confirmar  |  [F11] Pantalla Completa  |  [M] Audio",
            SCREEN_WIDTH / 2,
            36,
            arcade.color.LIGHT_GRAY,
            10.5,
            anchor_x="center",
        )

    def on_show_view(self):
        self.window.background_color = COLOR_FLOOR
        audio.stop_music()

    def _activate(self, idx: int):
        from src.views.lobby_view import LobbyView

        self.error_msg = ""
        if idx == 0:
            self.window.show_view(LobbyView(self.controllers))
        elif idx == 1:
            server = GameServer(port=DEFAULT_PORT)
            ok, info = server.start()
            if not ok:
                self.error_msg = f"No se pudo abrir puerto {DEFAULT_PORT}: {info}"
                return
            self.window.show_view(LobbyView(self.controllers, server=server))
        elif idx == 2:
            self.window.show_view(JoinOnlineView(self.controllers))
        elif idx == 3:
            from src.views.controls_view import ControlsView
            self.window.show_view(ControlsView(self))
        elif idx == 4:
            arcade.exit()

    def on_draw(self):
        self.clear()
        self.title_text.draw()
        self.subtitle_text.draw()

        for idx, (rx, ry, rw, rh) in enumerate(self.btn_rects):
            is_sel = idx == self.selected_idx
            bg = (68, 56, 98) if is_sel else (34, 30, 48)
            border = arcade.color.GOLD if is_sel else arcade.color.DIM_GRAY
            arcade.draw_lbwh_rectangle_filled(rx, ry, rw, rh, bg)
            arcade.draw_lbwh_rectangle_outline(rx, ry, rw, rh, border, 2.5 if is_sel else 1.2)
            self.btn_texts[idx].color = arcade.color.GOLD if is_sel else arcade.color.WHITE
            self.btn_texts[idx].draw()

        if self.error_msg:
            self.error_text.text = self.error_msg
            self.error_text.draw()

        self.hint_text.draw()

    def on_update(self, delta_time: float):
        if self.pad_cooldown > 0:
            self.pad_cooldown = max(0.0, self.pad_cooldown - delta_time)
            return
        for ctrl in self.controllers:
            if not ctrl:
                continue
            if getattr(ctrl, "a", False):
                self._activate(self.selected_idx)
                self.pad_cooldown = 0.25
                return
            ly = -getattr(ctrl, "lefty", 0.0)
            if abs(ly) > CONTROLLER_DEADZONE:
                step = -1 if ly > 0 else 1
                self.selected_idx = (self.selected_idx + step) % len(self.options)
                self.pad_cooldown = 0.2
                return

    def on_key_press(self, key, modifiers):
        if key in (arcade.key.W, arcade.key.UP):
            self.selected_idx = (self.selected_idx - 1) % len(self.options)
        elif key in (arcade.key.S, arcade.key.DOWN):
            self.selected_idx = (self.selected_idx + 1) % len(self.options)
        elif key in (arcade.key.ENTER, arcade.key.SPACE):
            self._activate(self.selected_idx)
        elif key == arcade.key.M:
            audio.toggle_mute()

    def on_mouse_press(self, x, y, button, modifiers):
        if button != arcade.MOUSE_BUTTON_LEFT:
            return
        for idx, (rx, ry, rw, rh) in enumerate(self.btn_rects):
            if rx <= x <= rx + rw and ry <= y <= ry + rh:
                self.selected_idx = idx
                self._activate(idx)
                return


class JoinOnlineView(arcade.View):
    """Pantalla para escribir la dirección IP:Puerto (Tailscale, Playit.gg o LAN) y conectarse al Host."""

    def __init__(self, controllers: list, initial_address: str = f"127.0.0.1:{DEFAULT_PORT}"):
        super().__init__()
        self.controllers = controllers
        self.address = initial_address
        self.status_msg = ""
        self.status_color = arcade.color.LIGHT_GRAY
        self.cursor_timer = 0.0

        self.title_text = arcade.Text(
            "UNIRSE A PARTIDA ONLINE",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 95,
            arcade.color.GOLD,
            26,
            anchor_x="center",
            bold=True,
        )
        self.prompt_text = arcade.Text(
            "Escribe la dirección IP:Puerto que te compartió el Host (Tailscale, Playit.gg o LAN):",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 165,
            arcade.color.LIGHT_GRAY,
            13,
            anchor_x="center",
        )
        self.input_rect = (SCREEN_WIDTH / 2 - 260, SCREEN_HEIGHT - 236, 520, 48)
        self.input_text = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 220,
            arcade.color.WHITE,
            18,
            anchor_x="center",
            bold=True,
        )
        self.connect_btn = (SCREEN_WIDTH / 2 - 140, SCREEN_HEIGHT - 315, 280, 44)
        self.connect_btn_text = arcade.Text(
            "CONECTAR [ENTER]",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 299,
            arcade.color.GOLD,
            14,
            anchor_x="center",
            bold=True,
        )
        self.status_text = arcade.Text(
            "",
            SCREEN_WIDTH / 2,
            150,
            arcade.color.ORANGE_RED,
            13,
            anchor_x="center",
            bold=True,
        )
        self.tip_text = arcade.Text(
            "Ejemplos:  100.80.12.5:7777 (Tailscale)   ·   ejemplo.gl.at.ply.gg:12345 (Playit.gg)   ·   [ESC] Volver",
            SCREEN_WIDTH / 2,
            52,
            arcade.color.LIGHT_GRAY,
            11,
            anchor_x="center",
        )

    def on_show_view(self):
        self.window.background_color = COLOR_FLOOR

    def _try_connect(self):
        from src.views.lobby_view import OnlineLobbyClientView

        client = GameClient()
        ok, info = client.connect(self.address)
        if not ok:
            self.status_msg = f"No se pudo conectar a {self.address}: {info}"
            self.status_color = arcade.color.ORANGE_RED
            return
        self.window.show_view(OnlineLobbyClientView(client, self.controllers))

    def on_draw(self):
        self.clear()
        self.title_text.draw()
        self.prompt_text.draw()

        ix, iy, iw, ih = self.input_rect
        arcade.draw_lbwh_rectangle_filled(ix, iy, iw, ih, (26, 22, 38))
        arcade.draw_lbwh_rectangle_outline(ix, iy, iw, ih, arcade.color.CYAN, 2)
        cursor = "_" if int(self.cursor_timer * 2.5) % 2 == 0 else " "
        self.input_text.text = self.address + cursor
        self.input_text.draw()

        bx, by, bw, bh = self.connect_btn
        arcade.draw_lbwh_rectangle_filled(bx, by, bw, bh, (56, 48, 86))
        arcade.draw_lbwh_rectangle_outline(bx, by, bw, bh, arcade.color.GOLD, 2)
        self.connect_btn_text.draw()

        if self.status_msg:
            self.status_text.text = self.status_msg
            self.status_text.color = self.status_color
            self.status_text.draw()

        self.tip_text.draw()

    def on_update(self, delta_time: float):
        self.cursor_timer += delta_time

    def on_text(self, text: str):
        for ch in text:
            if ch in "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ.-:" and len(self.address) < 64:
                self.address += ch

    def on_key_press(self, key, modifiers):
        if key == arcade.key.ESCAPE:
            self.window.show_view(MainMenuView(self.controllers))
        elif key == arcade.key.BACKSPACE:
            self.address = self.address[:-1]
        elif key == arcade.key.DELETE:
            self.address = ""
        elif key == arcade.key.ENTER:
            self._try_connect()

    def on_mouse_press(self, x, y, button, modifiers):
        if button != arcade.MOUSE_BUTTON_LEFT:
            return
        bx, by, bw, bh = self.connect_btn
        if bx <= x <= bx + bw and by <= y <= by + bh:
            self._try_connect()
