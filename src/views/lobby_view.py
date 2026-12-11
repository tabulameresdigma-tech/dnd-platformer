import os
import arcade
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, ANGEL_CLASSES, CLASS_KEYS, COLOR_FLOOR, CONTROLLER_DEADZONE

CLASS_ART_PATHS = {
    "fuego": "assets/portraits/mago_fuego.png",
    "oscuridad": "assets/portraits/maga_oscuridad.png",
    "naturaleza": "assets/portraits/maga_naturaleza.png",
    "rayo": "assets/portraits/mago_rayo.png",
    "caballero": "assets/portraits/caballero_muerte.png",
}

CLASS_DISPLAY_NAMES = {
    "caballero": "Jock (Caballero de la muerte)",
    "fuego": "Tabula (Mago fuego)",
    "naturaleza": "Sofia (Maga Naturaleza)",
    "oscuridad": "Vicky (Maga Oscuridad)",
    "rayo": "Mago de Rayo",
}


class LobbyView(arcade.View):
    def __init__(self, controllers: list):
        super().__init__()
        self.controllers = controllers

        self.slots = [
            {"id": 1, "joined": True,  "class_idx": 0, "input_type": "kb1", "controller": None, "hint": "A/D: Clase"},
            {"id": 2, "joined": False, "class_idx": 1, "input_type": "kb2", "controller": None, "hint": "F2: Unirse | Flechas: Clase"},
            {"id": 3, "joined": False, "class_idx": 2, "input_type": "pad", "controller": None, "hint": "Control: A Unirse | Stick: Clase"},
            {"id": 4, "joined": False, "class_idx": 4, "input_type": "pad", "controller": None, "hint": "Control: A Unirse | Stick: Clase"},
        ]

        # Cargar ilustraciones disponibles
        self.class_textures = {}
        for el_key, path in CLASS_ART_PATHS.items():
            if os.path.exists(path):
                try:
                    self.class_textures[el_key] = arcade.load_texture(path)
                except Exception as e:
                    print(f"No se pudo cargar {path}: {e}")

        self._assign_controllers()
        self.pad_cooldown = [0.0] * 4

        self.title_text = arcade.Text(
            "SELECCIÓN DE PERSONAJES (1 - 4 JUGADORES)",
            SCREEN_WIDTH / 2, SCREEN_HEIGHT - 60,
            arcade.color.GOLD, 24, anchor_x="center", bold=True,
        )
        self.start_text = arcade.Text(
            "Presiona ENTER para entrar a la mazmorra",
            SCREEN_WIDTH / 2, 45,
            arcade.color.WHITE, 16, anchor_x="center",
        )

        # Textos reutilizables por tarjeta (evita arcade.draw_text en on_draw)
        self.card_w, self.card_h = 200, 300
        self.card_gap = 24
        self.card_start_x = (SCREEN_WIDTH - (self.card_w * 4 + self.card_gap * 3)) / 2
        self.card_y = 110

        self.slot_texts = []
        for i, slot in enumerate(self.slots):
            cx = self.card_start_x + i * (self.card_w + self.card_gap) + self.card_w / 2
            y = self.card_y
            self.slot_texts.append({
                "header": arcade.Text(f"JUGADOR {slot['id']}", cx, y + self.card_h - 35, arcade.color.WHITE, 16, anchor_x="center", bold=True),
                "name": arcade.Text("", cx, y + 68, arcade.color.WHITE, 10, anchor_x="center", bold=True),
                "rol": arcade.Text("", cx, y + 50, arcade.color.LIGHT_GRAY, 10, anchor_x="center"),
                "stats": arcade.Text("", cx, y + 32, arcade.color.WHITE, 10, anchor_x="center"),
                "ready": arcade.Text("LISTO", cx, y + 10, arcade.color.LIME_GREEN, 11, anchor_x="center", bold=True),
                "empty": arcade.Text("VACÍO", cx, y + 150, arcade.color.GRAY, 16, anchor_x="center"),
                "hint": arcade.Text(slot["hint"], cx, y + 12, arcade.color.LIGHT_GRAY, 8, anchor_x="center"),
            })

    def _assign_controllers(self):
        start_slot = 2 if len(self.controllers) <= 2 else 1
        for i, ctrl in enumerate(self.controllers):
            idx = start_slot + i
            if idx < 4:
                self.slots[idx]["input_type"] = "pad"
                self.slots[idx]["controller"] = ctrl

    def on_show_view(self):
        self.window.background_color = COLOR_FLOOR

    def on_draw(self):
        self.clear()
        self.title_text.draw()
        self.start_text.draw()

        card_w, card_h = self.card_w, self.card_h
        gap = self.card_gap
        start_x = self.card_start_x
        y = self.card_y

        for i, slot in enumerate(self.slots):
            x = start_x + i * (card_w + gap)
            cx = x + card_w / 2
            texts = self.slot_texts[i]

            el_key = CLASS_KEYS[slot["class_idx"]]
            stats = ANGEL_CLASSES[el_key]

            bg_color = (55, 50, 70) if slot["joined"] else (30, 28, 38)
            border_color = stats["color"] if slot["joined"] else arcade.color.DIM_GRAY
            arcade.draw_lbwh_rectangle_filled(x, y, card_w, card_h, bg_color)

            illustration_tex = self.class_textures.get(el_key) if slot["joined"] else None

            if illustration_tex:
                padding = 4
                img_y = y + 70
                img_h = card_h - 110
                arcade.draw_texture_rect(
                    illustration_tex,
                    arcade.LBWH(x + padding, img_y, card_w - padding * 2, img_h),
                )
                arcade.draw_lbwh_rectangle_filled(x + padding, y + padding, card_w - padding * 2, 85, (18, 15, 25, 210))

            arcade.draw_lbwh_rectangle_outline(x, y, card_w, card_h, border_color, 3)
            texts["header"].draw()

            if slot["joined"]:
                display_name = CLASS_DISPLAY_NAMES.get(el_key, el_key.upper())
                if illustration_tex:
                    texts["name"].text = display_name
                    texts["name"].color = stats["color"]
                    texts["name"].y = y + 68
                    texts["rol"].text = stats["rol"]
                    texts["rol"].y = y + 50
                    texts["rol"].font_size = 10
                    texts["stats"].text = f"HP: {stats['hp']}  |  DMG: {stats['damage']}"
                    texts["stats"].y = y + 32
                    texts["stats"].font_size = 10
                    texts["ready"].y = y + 10
                    texts["ready"].font_size = 11
                else:
                    arcade.draw_lbwh_rectangle_filled(cx - 28, y + 175, 56, 56, stats["color"])
                    texts["name"].text = display_name
                    texts["name"].color = stats["color"]
                    texts["name"].y = y + 140
                    texts["rol"].text = stats["rol"]
                    texts["rol"].y = y + 115
                    texts["rol"].font_size = 12
                    texts["stats"].text = f"HP: {stats['hp']}  |  DMG: {stats['damage']}"
                    texts["stats"].y = y + 80
                    texts["stats"].font_size = 11
                    texts["ready"].y = y + 40
                    texts["ready"].font_size = 13

                texts["name"].draw()
                texts["rol"].draw()
                texts["stats"].draw()
                texts["ready"].draw()
            else:
                texts["empty"].draw()

            if not illustration_tex:
                texts["hint"].draw()

    def on_update(self, delta_time: float):
        for i, slot in enumerate(self.slots):
            if self.pad_cooldown[i] > 0:
                self.pad_cooldown[i] -= delta_time
                continue

            ctrl = slot["controller"]
            if not ctrl:
                continue

            if ctrl.a and not slot["joined"]:
                slot["joined"] = True
                self.pad_cooldown[i] = 0.3
            elif ctrl.b and slot["joined"]:
                slot["joined"] = False
                self.pad_cooldown[i] = 0.3
            elif slot["joined"] and abs(ctrl.leftx) > CONTROLLER_DEADZONE:
                step = 1 if ctrl.leftx > 0 else -1
                slot["class_idx"] = (slot["class_idx"] + step) % len(CLASS_KEYS)
                self.pad_cooldown[i] = 0.25

    def on_key_press(self, key, modifiers):
        if key == arcade.key.A:
            self.slots[0]["class_idx"] = (self.slots[0]["class_idx"] - 1) % len(CLASS_KEYS)
        elif key == arcade.key.D:
            self.slots[0]["class_idx"] = (self.slots[0]["class_idx"] + 1) % len(CLASS_KEYS)
        elif key == arcade.key.F2:
            self.slots[1]["joined"] = not self.slots[1]["joined"]
            self.slots[1]["input_type"] = "kb2"
        elif key == arcade.key.LEFT and self.slots[1]["joined"]:
            self.slots[1]["class_idx"] = (self.slots[1]["class_idx"] - 1) % len(CLASS_KEYS)
        elif key == arcade.key.RIGHT and self.slots[1]["joined"]:
            self.slots[1]["class_idx"] = (self.slots[1]["class_idx"] + 1) % len(CLASS_KEYS)
        elif key == arcade.key.ENTER:
            selected = [
                {
                    "id": s["id"],
                    "element": CLASS_KEYS[s["class_idx"]],
                    "input_type": s["input_type"],
                    "controller": s["controller"],
                }
                for s in self.slots if s["joined"]
            ]
            if selected:
                from main import GameView
                game_view = GameView(selected, self.controllers)
                game_view.setup()
                self.window.show_view(game_view)
