import arcade
from src.audio import audio
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, CONTROLLER_DEADZONE
from src.controls import controls


class PauseView(arcade.View):
    """Menú de pausa (ESC) con guía de controles para 1-4 jugadores."""

    def __init__(self, game_view):
        super().__init__()
        self.game_view = game_view
        self.selected_idx = 0
        self.pad_cooldown = 0.25

        self.title_text = arcade.Text(
            "JUEGO EN PAUSA",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 68,
            arcade.color.GOLD,
            26,
            anchor_x="center",
            bold=True,
        )

        self.options = [
            "Reanudar partida",
            "Pantalla Completa [F11]",
            "Audio",
            "Configurar Controles",
            "Reiniciar mazmorra",
            "Volver a Selección de Personajes",
        ]

        btn_w = 340
        btn_h = 36
        gap = 8
        start_x = 80
        top_y = SCREEN_HEIGHT - 142

        self.btn_rects = []
        self.btn_texts = []
        for idx, label in enumerate(self.options):
            by = top_y - idx * (btn_h + gap)
            self.btn_rects.append((start_x, by, btn_w, btn_h))
            self.btn_texts.append(
                arcade.Text(
                    label,
                    start_x + btn_w / 2,
                    by + 13,
                    arcade.color.WHITE,
                    13,
                    anchor_x="center",
                    bold=True,
                )
            )

        # Panel lateral de controles
        panel_x = 465
        panel_y = 145
        panel_w = 420
        panel_h = 260
        self.panel_rect = (panel_x, panel_y, panel_w, panel_h)
        self.controls_title = arcade.Text(
            "CONTROLES",
            panel_x + panel_w / 2,
            panel_y + panel_h - 30,
            arcade.color.GOLD,
            15,
            anchor_x="center",
            bold=True,
        )

        self.control_texts = []
        self._panel_pos = (panel_x, panel_y, panel_w, panel_h)
        self.refresh_control_labels()

    def refresh_control_labels(self):
        panel_x, panel_y, _panel_w, panel_h = self._panel_pos
        rk1 = controls.get_label("relic_p1")
        sk1 = controls.get_label("special_p1")
        ik1 = controls.get_label("interact_p1")
        pk1 = controls.get_label("potion_p1")
        rk2 = controls.get_label("relic_p2")
        control_lines = [
            ("Jugador 1 (Teclado + Ratón):", arcade.color.ORANGE_RED),
            ("  WASD: Mover  |  Click Izq: Atacar", arcade.color.LIGHT_GRAY),
            (f"  Click Der / {sk1}: Especial  |  [{rk1}]: Reliquia Activa", arcade.color.GOLD),
            (f"  {ik1}: Interactuar/Recoger  |  {pk1}: Poción", arcade.color.LIGHT_GRAY),
            ("Jugador 2 (Teclado):", arcade.color.SPRING_GREEN),
            (f"  Flechas: Mover  |  J: Atacar  |  K: Especial  |  [{rk2}]: Reliquia", arcade.color.LIGHT_GRAY),
            ("  Shift Der / L: Interactuar / Poción", arcade.color.LIGHT_GRAY),
            ("Mandos (Xbox / Switch / PC):", arcade.color.CYAN),
            ("  Stick Izq: Mover | Stick Der/A/RT: Atacar | B: Especial", arcade.color.LIGHT_GRAY),
            ("  RB / LB: Reliquia Activa | X: Interactuar | Y: Poción", arcade.color.GOLD),
            ("Generales: [F11] Pantalla Completa | [ESC] Pausa | [M] Audio", arcade.color.GOLD),
        ]
        self.control_texts = []
        for i, (line, col) in enumerate(control_lines):
            self.control_texts.append(
                arcade.Text(
                    line,
                    panel_x + 16,
                    panel_y + panel_h - 56 - i * 20,
                    col,
                    9.5,
                    bold=(col != arcade.color.LIGHT_GRAY),
                )
            )

        self.hint_text = arcade.Text(
            "[W/S o Flechas] Navegar  |  [ENTER / Click] Elegir  |  [ESC] Reanudar",
            SCREEN_WIDTH / 2,
            34,
            arcade.color.LIGHT_GRAY,
            11,
            anchor_x="center",
        )

    def on_show_view(self):
        self.window.background_color = (20, 18, 30)

    def _activate_option(self, idx: int):
        if idx == 0:
            self.window.show_view(self.game_view)
        elif idx == 1:
            if hasattr(self.window, "toggle_fullscreen"):
                self.window.toggle_fullscreen()
            else:
                self.window.set_fullscreen(not self.window.fullscreen)
        elif idx == 2:
            audio.toggle_mute()
        elif idx == 3:
            from src.views.controls_view import ControlsView
            self.window.show_view(ControlsView(self))
        elif idx == 4:
            from main import GameView
            gv = GameView(self.game_view.team_config, self.game_view.controllers, server=self.game_view.server)
            gv.setup()
            self.window.show_view(gv)
        elif idx == 5:
            audio.stop_music()
            if self.game_view.server:
                self.game_view.server.broadcast({"type": "return_lobby"})
            from src.views.lobby_view import LobbyView
            self.window.show_view(LobbyView(self.game_view.controllers, server=self.game_view.server))

    def on_draw(self):
        self.clear()
        self.title_text.draw()

        for idx, (rx, ry, rw, rh) in enumerate(self.btn_rects):
            is_sel = idx == self.selected_idx
            bg = (64, 54, 92) if is_sel else (34, 30, 48)
            border = arcade.color.GOLD if is_sel else arcade.color.DIM_GRAY
            arcade.draw_lbwh_rectangle_filled(rx, ry, rw, rh, bg)
            arcade.draw_lbwh_rectangle_outline(rx, ry, rw, rh, border, 2 if is_sel else 1)

            if idx == 1:
                self.btn_texts[idx].text = f"Pantalla: {'COMPLETA' if self.window.fullscreen else 'VENTANA'} [F11]"
            elif idx == 2:
                self.btn_texts[idx].text = f"Audio: {'SILENCIADO' if audio.muted else 'ACTIVADO'} [M]"
            self.btn_texts[idx].color = arcade.color.GOLD if is_sel else arcade.color.WHITE
            self.btn_texts[idx].draw()

        px, py, pw, ph = self.panel_rect
        arcade.draw_lbwh_rectangle_filled(px, py, pw, ph, (28, 25, 42))
        arcade.draw_lbwh_rectangle_outline(px, py, pw, ph, (110, 100, 145), 1.5)
        self.controls_title.draw()
        for t in self.control_texts:
            t.draw()

        self.hint_text.draw()

    def on_update(self, delta_time: float):
        if self.pad_cooldown > 0:
            self.pad_cooldown = max(0.0, self.pad_cooldown - delta_time)
            return

        for ctrl in self.game_view.controllers:
            if not ctrl:
                continue
            if getattr(ctrl, "b", False):
                self._activate_option(0)
                return
            if getattr(ctrl, "a", False):
                self._activate_option(self.selected_idx)
                self.pad_cooldown = 0.25
                return
            ly = -getattr(ctrl, "lefty", 0.0)
            if abs(ly) > CONTROLLER_DEADZONE:
                step = -1 if ly > 0 else 1
                self.selected_idx = (self.selected_idx + step) % len(self.options)
                self.pad_cooldown = 0.2
                return

    def on_key_press(self, key, modifiers):
        if key == arcade.key.ESCAPE:
            self._activate_option(0)
        elif key in (arcade.key.W, arcade.key.UP):
            self.selected_idx = (self.selected_idx - 1) % len(self.options)
        elif key in (arcade.key.S, arcade.key.DOWN):
            self.selected_idx = (self.selected_idx + 1) % len(self.options)
        elif key in (arcade.key.ENTER, arcade.key.SPACE):
            self._activate_option(self.selected_idx)
        elif key == arcade.key.M:
            audio.toggle_mute()

    def on_mouse_press(self, x, y, button, modifiers):
        if button != arcade.MOUSE_BUTTON_LEFT:
            return
        for idx, (rx, ry, rw, rh) in enumerate(self.btn_rects):
            if rx <= x <= rx + rw and ry <= y <= ry + rh:
                self.selected_idx = idx
                self._activate_option(idx)
                return
