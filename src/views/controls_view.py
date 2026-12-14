import arcade
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, COLOR_FLOOR
from src.controls import controls, ACTION_LABELS, get_key_name


class ControlsView(arcade.View):
    """Pantalla interactiva para configurar controles (incluyendo la tecla de Reliquia Activa, F por defecto)."""

    def __init__(self, return_view: arcade.View):
        super().__init__()
        self.return_view = return_view
        self.selected_idx = 0
        self.waiting_for_key = False
        self.status_msg = ""
        self.status_color = arcade.color.LIME_GREEN

        self.title_text = arcade.Text(
            "CONFIGURACIÓN DE CONTROLES",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 64,
            arcade.color.GOLD,
            24,
            anchor_x="center",
            bold=True,
        )
        self.subtitle_text = arcade.Text(
            "Selecciona una acción y pulsa ENTER o Click para asignar una nueva tecla (Reliquia por defecto: F)",
            SCREEN_WIDTH / 2,
            SCREEN_HEIGHT - 96,
            arcade.color.LIGHT_GRAY,
            11,
            anchor_x="center",
        )

        # Filas editables + botones Restaurar y Volver
        row_w, row_h, gap = 580, 42, 10
        rx = (SCREEN_WIDTH - row_w) / 2
        top_y = SCREEN_HEIGHT - 165

        self.row_rects = []
        self.row_labels = []
        self.row_keys = []
        for idx, (_act, label) in enumerate(ACTION_LABELS):
            ry = top_y - idx * (row_h + gap)
            self.row_rects.append((rx, ry, row_w, row_h))
            self.row_labels.append(arcade.Text(label, rx + 18, ry + 14, arcade.color.WHITE, 12, bold=True))
            self.row_keys.append(arcade.Text("", rx + row_w - 22, ry + 14, arcade.color.GOLD, 13, anchor_x="right", bold=True))

        # Dos botones inferiores: Restaurar por defecto y Volver
        btn_y = top_y - len(ACTION_LABELS) * (row_h + gap) - 18
        self.reset_rect = (rx, btn_y, 275, 42)
        self.back_rect = (rx + row_w - 275, btn_y, 275, 42)
        self.reset_text = arcade.Text("Restaurar por defecto", rx + 137.5, btn_y + 14, arcade.color.WHITE, 12, anchor_x="center", bold=True)
        self.back_text = arcade.Text("Volver [ESC]", rx + row_w - 137.5, btn_y + 14, arcade.color.WHITE, 12, anchor_x="center", bold=True)

        self.total_items = len(ACTION_LABELS) + 2
        self.status_text = arcade.Text("", SCREEN_WIDTH / 2, 68, arcade.color.LIME_GREEN, 12, anchor_x="center", bold=True)
        self.hint_text = arcade.Text(
            "[W/S o Flechas] Mover  |  [ENTER / Click] Cambiar tecla  |  [ESC] Cancelar / Volver",
            SCREEN_WIDTH / 2,
            32,
            arcade.color.LIGHT_GRAY,
            10,
            anchor_x="center",
        )

    def on_show_view(self):
        self.window.background_color = (20, 18, 30)

    def _go_back(self):
        # Si regresamos a PauseView, refrescar su texto de controles
        if hasattr(self.return_view, "refresh_control_labels"):
            self.return_view.refresh_control_labels()
        self.window.show_view(self.return_view)

    def on_draw(self):
        self.clear()
        self.title_text.draw()
        self.subtitle_text.draw()

        for idx, (act, _label) in enumerate(ACTION_LABELS):
            rx, ry, rw, rh = self.row_rects[idx]
            is_sel = idx == self.selected_idx
            is_wait = is_sel and self.waiting_for_key
            bg = (86, 46, 56) if is_wait else ((58, 50, 88) if is_sel else (32, 28, 46))
            border = arcade.color.CYAN if is_wait else (arcade.color.GOLD if is_sel else arcade.color.DIM_GRAY)
            arcade.draw_lbwh_rectangle_filled(rx, ry, rw, rh, bg)
            arcade.draw_lbwh_rectangle_outline(rx, ry, rw, rh, border, 2.2 if is_sel else 1.2)

            self.row_labels[idx].color = arcade.color.GOLD if is_sel else arcade.color.WHITE
            self.row_labels[idx].draw()

            self.row_keys[idx].text = "PULSA UNA TECLA..." if is_wait else f"[ {controls.get_label(act)} ]"
            self.row_keys[idx].color = arcade.color.CYAN if is_wait else arcade.color.GOLD
            self.row_keys[idx].draw()

        # Botón Restaurar
        r_sel = self.selected_idx == len(ACTION_LABELS)
        bx, by, bw, bh = self.reset_rect
        arcade.draw_lbwh_rectangle_filled(bx, by, bw, bh, (64, 52, 92) if r_sel else (34, 30, 48))
        arcade.draw_lbwh_rectangle_outline(bx, by, bw, bh, arcade.color.GOLD if r_sel else arcade.color.DIM_GRAY, 2 if r_sel else 1.2)
        self.reset_text.color = arcade.color.GOLD if r_sel else arcade.color.WHITE
        self.reset_text.draw()

        # Botón Volver
        b_sel = self.selected_idx == len(ACTION_LABELS) + 1
        bx, by, bw, bh = self.back_rect
        arcade.draw_lbwh_rectangle_filled(bx, by, bw, bh, (64, 52, 92) if b_sel else (34, 30, 48))
        arcade.draw_lbwh_rectangle_outline(bx, by, bw, bh, arcade.color.GOLD if b_sel else arcade.color.DIM_GRAY, 2 if b_sel else 1.2)
        self.back_text.color = arcade.color.GOLD if b_sel else arcade.color.WHITE
        self.back_text.draw()

        if self.status_msg:
            self.status_text.text = self.status_msg
            self.status_text.color = self.status_color
            self.status_text.draw()
        self.hint_text.draw()

    def _activate_selected(self):
        if self.selected_idx < len(ACTION_LABELS):
            self.waiting_for_key = True
            self.status_msg = f"Pulsa la nueva tecla para '{ACTION_LABELS[self.selected_idx][1]}' (ESC para cancelar)"
            self.status_color = arcade.color.CYAN
        elif self.selected_idx == len(ACTION_LABELS):
            controls.reset_defaults()
            self.status_msg = "Controles restaurados a los valores por defecto (Reliquia = F)"
            self.status_color = arcade.color.LIME_GREEN
        else:
            self._go_back()

    def on_key_press(self, key, modifiers):
        if self.waiting_for_key:
            self.waiting_for_key = False
            if key == arcade.key.ESCAPE:
                self.status_msg = "Cambio cancelado"
                self.status_color = arcade.color.LIGHT_GRAY
                return
            act = ACTION_LABELS[self.selected_idx][0]
            ok, msg = controls.set(act, key)
            self.status_msg = f"{ACTION_LABELS[self.selected_idx][1]}: {msg}"
            self.status_color = arcade.color.LIME_GREEN if ok else arcade.color.ORANGE_RED
            return

        if key == arcade.key.ESCAPE:
            self._go_back()
        elif key in (arcade.key.W, arcade.key.UP):
            self.selected_idx = (self.selected_idx - 1) % self.total_items
        elif key in (arcade.key.S, arcade.key.DOWN):
            self.selected_idx = (self.selected_idx + 1) % self.total_items
        elif key in (arcade.key.ENTER, arcade.key.SPACE):
            self._activate_selected()

    def on_mouse_press(self, x, y, button, modifiers):
        if button != arcade.MOUSE_BUTTON_LEFT or self.waiting_for_key:
            return
        for idx, (rx, ry, rw, rh) in enumerate(self.row_rects):
            if rx <= x <= rx + rw and ry <= y <= ry + rh:
                self.selected_idx = idx
                self._activate_selected()
                return
        bx, by, bw, bh = self.reset_rect
        if bx <= x <= bx + bw and by <= y <= by + bh:
            self.selected_idx = len(ACTION_LABELS)
            self._activate_selected()
            return
        bx, by, bw, bh = self.back_rect
        if bx <= x <= bx + bw and by <= y <= by + bh:
            self.selected_idx = len(ACTION_LABELS) + 1
            self._activate_selected()
            return
