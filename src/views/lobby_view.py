import os
import arcade
from src.config import SCREEN_WIDTH, SCREEN_HEIGHT, ANGEL_CLASSES, CLASS_KEYS, COLOR_FLOOR, CONTROLLER_DEADZONE
from src.paths import resource_path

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


def _load_portrait_textures() -> dict:
    textures = {}
    for el_key, rel_path in CLASS_ART_PATHS.items():
        path = resource_path(rel_path)
        if os.path.exists(path):
            try:
                textures[el_key] = arcade.load_texture(path)
            except Exception as e:
                print(f"No se pudo cargar {path}: {e}")
    return textures


class LobbyView(arcade.View):
    """Selección de personajes (funciona tanto en Cooperativo Local como en modo Host Online)."""

    def __init__(self, controllers: list, server=None):
        super().__init__()
        self.controllers = controllers
        self.server = server
        self.is_online_host = server is not None

        if self.is_online_host:
            self.slots = [
                {"id": 1, "joined": True,  "class_idx": 0, "input_type": "kb1", "controller": None, "hint": "HOST · A/D: Clase"},
                {"id": 2, "joined": False, "class_idx": 1, "input_type": "net", "controller": None, "hint": "Esperando jugador online..."},
                {"id": 3, "joined": False, "class_idx": 2, "input_type": "net", "controller": None, "hint": "Esperando jugador online..."},
                {"id": 4, "joined": False, "class_idx": 4, "input_type": "net", "controller": None, "hint": "Esperando jugador online..."},
            ]
        else:
            self.slots = [
                {"id": 1, "joined": True,  "class_idx": 0, "input_type": "kb1", "controller": None, "hint": "A/D: Clase"},
                {"id": 2, "joined": False, "class_idx": 1, "input_type": "kb2", "controller": None, "hint": "F2: Unirse | Flechas: Clase"},
                {"id": 3, "joined": False, "class_idx": 2, "input_type": "pad", "controller": None, "hint": "Control: A Unirse | Stick: Clase"},
                {"id": 4, "joined": False, "class_idx": 4, "input_type": "pad", "controller": None, "hint": "Control: A Unirse | Stick: Clase"},
            ]

        self.class_textures = _load_portrait_textures()
        if not self.is_online_host:
            self._assign_controllers()
        self.pad_cooldown = [0.0] * 4

        title = (
            "LOBBY ONLINE (HOST) — LA TUMBA DE TABULA"
            if self.is_online_host
            else "SELECCIÓN DE PERSONAJES (1 - 4 JUGADORES)"
        )
        self.title_text = arcade.Text(
            title,
            SCREEN_WIDTH / 2, SCREEN_HEIGHT - 50,
            arcade.color.GOLD, 22, anchor_x="center", bold=True,
        )
        info_str = (
            f"Comparte tu dirección: {server.local_ip}:{server.port}  (o tu IP Tailscale / Playit.gg)  ·  [ESC] Cancelar"
            if self.is_online_host
            else "[ESC] Volver al Menú Principal"
        )
        self.net_info_text = arcade.Text(
            info_str,
            SCREEN_WIDTH / 2, SCREEN_HEIGHT - 78,
            arcade.color.CYAN if self.is_online_host else arcade.color.LIGHT_GRAY,
            11, anchor_x="center", bold=self.is_online_host,
        )
        self.start_text = arcade.Text(
            "Presiona ENTER para entrar a la mazmorra",
            SCREEN_WIDTH / 2, 42,
            arcade.color.WHITE, 15, anchor_x="center",
        )

        self.card_w, self.card_h = 200, 300
        self.card_gap = 24
        self.card_start_x = (SCREEN_WIDTH - (self.card_w * 4 + self.card_gap * 3)) / 2
        self.card_y = 100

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

        if self.is_online_host:
            # Sincronizar clientes ya conectados si volvemos desde EndGameView
            for pid in self.server.connected_ids():
                idx = pid - 1
                if 1 <= idx < 4:
                    self.slots[idx]["joined"] = True
                    self.slots[idx]["input_type"] = "net"
            self._broadcast_lobby_state()

    def _assign_controllers(self):
        start_slot = 2 if len(self.controllers) <= 2 else 1
        for i, ctrl in enumerate(self.controllers):
            idx = start_slot + i
            if idx < 4:
                self.slots[idx]["input_type"] = "pad"
                self.slots[idx]["controller"] = ctrl

    def _broadcast_lobby_state(self):
        if not self.server:
            return
        payload = {
            "type": "lobby_state",
            "slots": [
                {"id": s["id"], "joined": s["joined"], "class_idx": s["class_idx"]}
                for s in self.slots
            ],
        }
        self.server.broadcast(payload)

    def on_show_view(self):
        self.window.background_color = COLOR_FLOOR

    def on_draw(self):
        self.clear()
        self.title_text.draw()
        self.net_info_text.draw()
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
                ready_label = "HOST LISTO" if (self.is_online_host and i == 0) else (
                    "ONLINE LISTO" if slot["input_type"] == "net" else "LISTO"
                )
                texts["ready"].text = ready_label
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
        if self.server:
            changed = False
            for pid, msg in self.server.poll():
                idx = pid - 1
                if not (1 <= idx < 4):
                    continue
                mtype = msg.get("type")
                if mtype == "_connected":
                    self.slots[idx]["joined"] = True
                    self.slots[idx]["input_type"] = "net"
                    changed = True
                elif mtype == "_disconnected":
                    self.slots[idx]["joined"] = False
                    changed = True
                elif mtype == "lobby_class" and self.slots[idx]["joined"]:
                    step = 1 if msg.get("step", 1) > 0 else -1
                    self.slots[idx]["class_idx"] = (self.slots[idx]["class_idx"] + step) % len(CLASS_KEYS)
                    changed = True
            if changed:
                self._broadcast_lobby_state()

        if not self.is_online_host:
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
        if key == arcade.key.ESCAPE:
            if self.server:
                self.server.stop()
            from src.views.menu_view import MainMenuView
            self.window.show_view(MainMenuView(self.controllers))
            return

        if key == arcade.key.A:
            self.slots[0]["class_idx"] = (self.slots[0]["class_idx"] - 1) % len(CLASS_KEYS)
            self._broadcast_lobby_state()
        elif key == arcade.key.D:
            self.slots[0]["class_idx"] = (self.slots[0]["class_idx"] + 1) % len(CLASS_KEYS)
            self._broadcast_lobby_state()
        elif not self.is_online_host and key == arcade.key.F2:
            self.slots[1]["joined"] = not self.slots[1]["joined"]
            self.slots[1]["input_type"] = "kb2"
        elif not self.is_online_host and key == arcade.key.LEFT and self.slots[1]["joined"]:
            self.slots[1]["class_idx"] = (self.slots[1]["class_idx"] - 1) % len(CLASS_KEYS)
        elif not self.is_online_host and key == arcade.key.RIGHT and self.slots[1]["joined"]:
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
                if self.server:
                    self.server.broadcast({"type": "start_game"})
                from main import GameView
                game_view = GameView(selected, self.controllers, server=self.server)
                game_view.setup()
                self.window.show_view(game_view)


class OnlineLobbyClientView(arcade.View):
    """Lobby de espera para clientes conectados a un Host online."""

    def __init__(self, client, controllers: list):
        super().__init__()
        self.client = client
        self.controllers = controllers
        self.class_textures = _load_portrait_textures()
        self.slots = [
            {"id": i + 1, "joined": i == 0, "class_idx": i % len(CLASS_KEYS)}
            for i in range(4)
        ]
        self.status_msg = f"Conectado a {client.remote_address} — Esperando al Host..."

        self.title_text = arcade.Text(
            "LOBBY ONLINE (CLIENTE)",
            SCREEN_WIDTH / 2, SCREEN_HEIGHT - 50,
            arcade.color.CYAN, 22, anchor_x="center", bold=True,
        )
        self.status_text = arcade.Text(
            self.status_msg,
            SCREEN_WIDTH / 2, SCREEN_HEIGHT - 78,
            arcade.color.LIGHT_GRAY, 11, anchor_x="center",
        )
        self.hint_text = arcade.Text(
            "[A / D o Flechas] Cambiar tu personaje  |  [ESC] Desconectar",
            SCREEN_WIDTH / 2, 42,
            arcade.color.GOLD, 13, anchor_x="center", bold=True,
        )

        self.card_w, self.card_h = 200, 300
        self.card_gap = 24
        self.card_start_x = (SCREEN_WIDTH - (self.card_w * 4 + self.card_gap * 3)) / 2
        self.card_y = 100

        self.slot_texts = []
        for i in range(4):
            cx = self.card_start_x + i * (self.card_w + self.card_gap) + self.card_w / 2
            y = self.card_y
            self.slot_texts.append({
                "header": arcade.Text(f"JUGADOR {i + 1}", cx, y + self.card_h - 35, arcade.color.WHITE, 16, anchor_x="center", bold=True),
                "name": arcade.Text("", cx, y + 68, arcade.color.WHITE, 10, anchor_x="center", bold=True),
                "rol": arcade.Text("", cx, y + 50, arcade.color.LIGHT_GRAY, 10, anchor_x="center"),
                "stats": arcade.Text("", cx, y + 32, arcade.color.WHITE, 10, anchor_x="center"),
                "ready": arcade.Text("ONLINE", cx, y + 10, arcade.color.LIME_GREEN, 11, anchor_x="center", bold=True),
                "empty": arcade.Text("VACÍO", cx, y + 150, arcade.color.GRAY, 16, anchor_x="center"),
            })

    def on_show_view(self):
        self.window.background_color = COLOR_FLOOR

    def on_draw(self):
        self.clear()
        self.title_text.draw()
        my_pid = self.client.player_id
        self.status_text.text = (
            f"Conectado a {self.client.remote_address} · Eres JUGADOR {my_pid} · Esperando que el Host inicie..."
            if my_pid else self.status_msg
        )
        self.status_text.draw()
        self.hint_text.draw()

        y = self.card_y
        for i, slot in enumerate(self.slots):
            x = self.card_start_x + i * (self.card_w + self.card_gap)
            texts = self.slot_texts[i]
            el_key = CLASS_KEYS[slot["class_idx"] % len(CLASS_KEYS)]
            stats = ANGEL_CLASSES[el_key]
            is_me = (my_pid == slot["id"])

            bg_color = (65, 58, 86) if is_me else ((55, 50, 70) if slot["joined"] else (30, 28, 38))
            border_color = arcade.color.GOLD if is_me else (stats["color"] if slot["joined"] else arcade.color.DIM_GRAY)
            arcade.draw_lbwh_rectangle_filled(x, y, self.card_w, self.card_h, bg_color)

            illustration_tex = self.class_textures.get(el_key) if slot["joined"] else None
            if illustration_tex:
                padding = 4
                arcade.draw_texture_rect(
                    illustration_tex,
                    arcade.LBWH(x + padding, y + 70, self.card_w - padding * 2, self.card_h - 110),
                )
                arcade.draw_lbwh_rectangle_filled(x + padding, y + padding, self.card_w - padding * 2, 85, (18, 15, 25, 210))

            arcade.draw_lbwh_rectangle_outline(x, y, self.card_w, self.card_h, border_color, 3.5 if is_me else 2.5)
            texts["header"].text = f"JUGADOR {slot['id']} (TÚ)" if is_me else f"JUGADOR {slot['id']}"
            texts["header"].color = arcade.color.GOLD if is_me else arcade.color.WHITE
            texts["header"].draw()

            if slot["joined"]:
                texts["name"].text = CLASS_DISPLAY_NAMES.get(el_key, el_key.upper())
                texts["name"].color = stats["color"]
                texts["rol"].text = stats["rol"]
                texts["stats"].text = f"HP: {stats['hp']}  |  DMG: {stats['damage']}"
                texts["ready"].text = "HOST" if slot["id"] == 1 else ("TÚ · LISTO" if is_me else "ONLINE")
                texts["name"].draw()
                texts["rol"].draw()
                texts["stats"].draw()
                texts["ready"].draw()
            else:
                texts["empty"].draw()

    def on_update(self, delta_time: float):
        for msg in self.client.poll():
            mtype = msg.get("type")
            if mtype == "lobby_state":
                self.slots = msg.get("slots", self.slots)
            elif mtype == "start_game":
                from src.views.online_client_view import OnlineClientView
                self.window.show_view(OnlineClientView(self.client, self.controllers))
                return
            elif mtype in ("_disconnected", "error"):
                self.client.close()
                from src.views.menu_view import MainMenuView
                mv = MainMenuView(self.controllers)
                mv.error_msg = msg.get("message", "Desconectado del Host.")
                self.window.show_view(mv)
                return

    def on_key_press(self, key, modifiers):
        if key == arcade.key.ESCAPE:
            self.client.close()
            from src.views.menu_view import MainMenuView
            self.window.show_view(MainMenuView(self.controllers))
        elif key in (arcade.key.A, arcade.key.LEFT):
            self.client.send({"type": "lobby_class", "step": -1})
        elif key in (arcade.key.D, arcade.key.RIGHT):
            self.client.send({"type": "lobby_class", "step": 1})
