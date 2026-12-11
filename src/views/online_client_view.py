import math
import arcade
from src.audio import audio
from src.config import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    COLOR_FLOOR,
    SHOP_UPGRADES,
    MAX_POTIONS,
    MAX_POTIONS_PER_STAGE,
    CONTROLLER_DEADZONE,
    SHOP_INTERACT_RADIUS,
)
from src.dungeon.room import Room
from src.dungeon.traps import (
    _get_crusher_texture,
    _get_arrow_box_texture,
    _get_dart_texture,
    _get_fireball_texture,
)
from src.entities.boss import (
    _get_shield_texture,
    _get_tentacle_texture,
    _get_tentacle_spell_texture,
    _get_big_portal_texture,
)
from src.entities.enemy import _get_mage_orb_texture
from src.entities.spell import _get_spell_texture, _get_slash_texture
from src.entities.treasure import (
    _load_or_build_chest_texture,
    _load_or_build_shopkeeper_texture,
    RewardBanner,
)
from src.graphics.animation import load_character_animations
from src.graphics.hud import GameHUD, StageWelcomeOverlay
from src.graphics.vfx import VFXManager


class _MirrorPlayer:
    """Adaptador ligero para reutilizar GameHUD en el cliente sin lógica de físicas local."""
    def __init__(self, d: dict):
        self.player_id = d["id"]
        self.element = d["el"]
        self.hp = d["hp"]
        self.max_hp = d["mhp"]
        self.gold = d["g"]
        self.potions = d["pot"]
        self.potions_bought_this_stage = d.get("pb", 0)
        self.special_timer = d["st"]
        self.special_cooldown_duration = d["scd"]
        self.is_alive = d["hp"] > 0
        self.is_shield_blocking = d.get("sh", False)
        self.spell_color = tuple(d.get("col", (255, 255, 255)))
        self.damage = d.get("dmg", 20)
        self.move_speed = d.get("spd", 4.5)
        self.upgrade_levels = d.get("ulvl", {})
        self.center_x = d["x"]
        self.center_y = d["y"]

    def get_upgrade_level(self, uid: str) -> int:
        return self.upgrade_levels.get(uid, 0)

    def get_upgrade_cost(self, cfg: dict):
        if cfg["id"] == "heal":
            if self.potions >= MAX_POTIONS or self.potions_bought_this_stage >= MAX_POTIONS_PER_STAGE:
                return None
            return cfg["costs"][0]
        lvl = self.get_upgrade_level(cfg["id"])
        return None if lvl >= len(cfg["costs"]) else cfg["costs"][lvl]


class _MirrorRoom:
    def __init__(self, r: dict):
        self.coords = tuple(r["c"])
        self.visited = r["v"]
        self.cleared = r["cl"]
        self.is_boss_room = r["b"]
        self.trap_configs = [1] if r["t"] else []
        self.shopkeeper = True if r["s"] else None
        self.chest = None
        if r.get("ch"):
            self.chest = type("Ch", (), {"is_opened": r["ch"] == "opened"})()


class _MirrorDungeon:
    def __init__(self, snap: dict):
        self.stage = snap.get("stage", 1)
        self.current_coords = tuple(snap.get("rc", (0, 0)))
        self.rooms = {}
        for r in snap.get("map", []):
            mr = _MirrorRoom(r)
            self.rooms[mr.coords] = mr
        if self.current_coords not in self.rooms:
            self.rooms[self.current_coords] = _MirrorRoom({
                "c": list(self.current_coords), "v": True, "cl": True, "b": False, "t": False, "s": False
            })

    @property
    def current_room(self):
        return self.rooms[self.current_coords]


class OnlineClientView(arcade.View):
    """Vista del cliente conectado al Host: envía inputs y renderiza snapshots en tiempo real."""

    def __init__(self, client, controllers: list):
        super().__init__()
        self.client = client
        self.controllers = controllers
        self.my_pid = client.player_id or 2

        self.keys_pressed = set()
        self.mouse_x = SCREEN_WIDTH / 2
        self.mouse_y = SCREEN_HEIGHT / 2
        self._pending_shoot = False
        self._pending_special = False
        self._pending_interact = False
        self._pending_potion = False
        self._input_send_timer = 0.0

        self.snapshot: dict | None = None
        self._room_sig = None
        self._tile_room: Room | None = None

        self.vfx = VFXManager()
        self.reward_banner = RewardBanner()
        self.stage_welcome = StageWelcomeOverlay()
        self.hud: GameHUD | None = None
        self._hud_player_count = 0

        self.world_camera = arcade.camera.Camera2D()
        self.ui_camera = arcade.camera.Camera2D()

        # Tienda remota inline para que el cliente compre mejoras sin pausar al Host
        self.shop_open = False
        self.shop_selected = 0
        self.shop_feedback = ""
        self.shop_feedback_ok = True
        self.shop_feedback_timer = 0.0

        # Textos reutilizables (cero draw_text)
        self.waiting_text = arcade.Text("Sincronizando con el Host...", SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2, arcade.color.GOLD, 18, anchor_x="center", bold=True)
        self.overlay_title = arcade.Text("", SCREEN_WIDTH / 2, SCREEN_HEIGHT - 120, arcade.color.GOLD, 24, anchor_x="center", bold=True)
        self.overlay_body = arcade.Text("", SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2 + 20, arcade.color.WHITE, 15, anchor_x="center")
        self.overlay_sub = arcade.Text("", SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2 - 20, arcade.color.CYAN, 13, anchor_x="center")
        self.overlay_hint = arcade.Text("Esperando al Host para continuar...  ([ESC] Desconectar)", SCREEN_WIDTH / 2, 85, arcade.color.LIGHT_GRAY, 13, anchor_x="center")
        self.boss_title_label = arcade.Text("", SCREEN_WIDTH / 2, 34, arcade.color.GOLD, 11, anchor_x="center", bold=True)
        self.boss_shield_label = arcade.Text("", SCREEN_WIDTH / 2, 0, arcade.color.CYAN, 11, anchor_x="center", bold=True)
        self.boss_ray_label = arcade.Text("", SCREEN_WIDTH / 2, 72, arcade.color.YELLOW, 14, anchor_x="center", bold=True)
        self.portal_label = arcade.Text("", SCREEN_WIDTH / 2, SCREEN_HEIGHT - 102, arcade.color.GOLD, 11, anchor_x="center", bold=True)
        self.shop_npc_label = arcade.Text("MERCADER", 0, 0, arcade.color.GOLD, 10, anchor_x="center", bold=True)
        self.shop_npc_prompt = arcade.Text("[E / X] Tienda de Mejoras", 0, 0, arcade.color.LIME_GREEN, 10, anchor_x="center", bold=True)
        self.player_labels = [arcade.Text(f"P{i}", 0, 0, arcade.color.WHITE, 10, anchor_x="center") for i in range(1, 5)]

        # Textos del panel de tienda inline
        self.shop_title = arcade.Text("TIENDA ONLINE — TUS MEJORAS", SCREEN_WIDTH / 2, SCREEN_HEIGHT - 96, arcade.color.GOLD, 17, anchor_x="center", bold=True)
        self.shop_stats = arcade.Text("", SCREEN_WIDTH / 2, SCREEN_HEIGHT - 124, arcade.color.CYAN, 11, anchor_x="center")
        self.shop_fb_label = arcade.Text("", SCREEN_WIDTH / 2, 102, arcade.color.LIME_GREEN, 12, anchor_x="center", bold=True)
        self.shop_hint = arcade.Text("[W/S] Elegir  |  [ENTER/Click] Comprar  |  [ESC] Cerrar Tienda", SCREEN_WIDTH / 2, 74, arcade.color.LIGHT_GRAY, 10, anchor_x="center")
        self.shop_rows = []
        row_w, row_h = 620, 44
        rx = (SCREEN_WIDTH - row_w) / 2
        top_y = SCREEN_HEIGHT - 186
        for i, up in enumerate(SHOP_UPGRADES):
            ry = top_y - i * (row_h + 8)
            self.shop_rows.append({
                "rect": (rx, ry, row_w, row_h),
                "name": arcade.Text(up["name"], rx + 14, ry + 23, arcade.color.WHITE, 12, bold=True),
                "desc": arcade.Text(up["desc"], rx + 14, ry + 7, arcade.color.LIGHT_GRAY, 9),
                "lvl": arcade.Text("", rx + row_w - 155, ry + 15, arcade.color.CYAN, 10, anchor_x="center", bold=True),
                "cost": arcade.Text("", rx + row_w - 58, ry + 15, arcade.color.GOLD, 12, anchor_x="center", bold=True),
            })

    def on_show_view(self):
        self.window.background_color = COLOR_FLOOR
        self.keys_pressed.clear()
        audio.play_music("bgm_dungeon")

    def _get_my_player_dict(self) -> dict | None:
        if not self.snapshot:
            return None
        for p in self.snapshot.get("players", []):
            if p["id"] == self.my_pid:
                return p
        return None

    def _is_near_shopkeeper(self) -> bool:
        if not self.snapshot or not self.snapshot.get("shop"):
            return False
        me = self._get_my_player_dict()
        if not me or me["hp"] <= 0:
            return False
        sx, sy = self.snapshot["shop"]
        return math.hypot(me["x"] - sx, me["y"] - sy) <= SHOP_INTERACT_RADIUS

    def _rebuild_room_if_needed(self, snap: dict):
        rm = snap.get("rm")
        if not rm:
            return
        sig = (snap.get("stage"), tuple(snap.get("rc", (0, 0))), tuple(sorted(rm.get("doors", []))), rm.get("cl"))
        if sig == self._room_sig and self._tile_room is not None:
            return
        self._room_sig = sig
        self._tile_room = Room(
            coords=tuple(snap["rc"]),
            doors=set(rm.get("doors", [])),
            enemy_spawns=[] if rm.get("cl") else [(0, 0)],
            pillars=[tuple(p) for p in rm.get("pillars", [])],
            is_boss_room=rm.get("boss", False),
        )
        if rm.get("cl"):
            self._tile_room.unlock_doors()
        audio.play_music("bgm_boss" if (rm.get("boss") and not rm.get("cl")) else "bgm_dungeon")

    def _handle_events(self, events: list[dict]):
        for ev in events:
            et = ev.get("t")
            if et == "sfx":
                audio.play_sfx(ev["n"], volume=ev.get("v", 0.5))
            elif et == "burst":
                self.vfx.burst(ev["x"], ev["y"], tuple(ev["c"]), count=ev.get("n", 8), speed=ev.get("s", 120), size=ev.get("sz", 10))
            elif et == "ring":
                self.vfx.ring_burst(ev["x"], ev["y"], tuple(ev["c"]), count=ev.get("n", 14), speed=ev.get("s", 160))
            elif et == "txt":
                self.vfx.spawn_text(ev["m"], ev["x"], ev["y"], tuple(ev["c"]), ev.get("sz", 12))
            elif et == "shake":
                self.vfx.add_shake(ev.get("i", 5.0), ev.get("d", 0.2))
            elif et == "banner":
                self.reward_banner.show(ev["m"], duration=ev.get("d", 2.4), color=tuple(ev.get("c", (255, 215, 0))))
            elif et == "welcome":
                self.stage_welcome.show(ev["stage"])

    def _send_inputs(self):
        if self.shop_open:
            dx, dy = 0.0, 0.0
        else:
            dx = (1.0 if arcade.key.D in self.keys_pressed or arcade.key.RIGHT in self.keys_pressed else 0.0) - (
                1.0 if arcade.key.A in self.keys_pressed or arcade.key.LEFT in self.keys_pressed else 0.0
            )
            dy = (1.0 if arcade.key.W in self.keys_pressed or arcade.key.UP in self.keys_pressed else 0.0) - (
                1.0 if arcade.key.S in self.keys_pressed or arcade.key.DOWN in self.keys_pressed else 0.0
            )
            if self.controllers and dx == 0 and dy == 0:
                ctrl = self.controllers[0]
                if abs(ctrl.leftx) > CONTROLLER_DEADZONE:
                    dx = ctrl.leftx
                if abs(ctrl.lefty) > CONTROLLER_DEADZONE:
                    dy = -ctrl.lefty

        payload = {
            "type": "input",
            "dx": round(dx, 2),
            "dy": round(dy, 2),
            "ax": round(self.mouse_x, 1),
            "ay": round(self.mouse_y, 1),
            "sh": self._pending_shoot,
            "sp": self._pending_special,
            "it": self._pending_interact,
            "pt": self._pending_potion,
        }
        self._pending_shoot = False
        self._pending_special = False
        self._pending_interact = False
        self._pending_potion = False
        self.client.send(payload)

    def on_update(self, delta_time: float):
        self.vfx.update(delta_time)
        self.reward_banner.update(delta_time)
        self.stage_welcome.update(delta_time)
        if self.shop_feedback_timer > 0:
            self.shop_feedback_timer = max(0.0, self.shop_feedback_timer - delta_time)

        for msg in self.client.poll():
            mtype = msg.get("type")
            if mtype == "snapshot":
                self.snapshot = msg
                self._rebuild_room_if_needed(msg)
                self._handle_events(msg.get("ev", []))
                players_data = msg.get("players", [])
                if len(players_data) != self._hud_player_count and players_data:
                    self._hud_player_count = len(players_data)
                    self.hud = GameHUD([_MirrorPlayer(p) for p in players_data])
            elif mtype == "shop_feedback":
                self.shop_feedback = msg.get("msg", "")
                self.shop_feedback_ok = bool(msg.get("ok", False))
                self.shop_feedback_timer = 2.4
                if self.shop_feedback_ok:
                    audio.play_sfx("shop_buy")
            elif mtype == "return_lobby":
                from src.views.lobby_view import OnlineLobbyClientView
                self.window.show_view(OnlineLobbyClientView(self.client, self.controllers))
                return
            elif mtype == "_disconnected":
                self.client.close()
                from src.views.menu_view import MainMenuView
                mv = MainMenuView(self.controllers)
                mv.error_msg = "Se perdió la conexión con el Host."
                self.window.show_view(mv)
                return

        self._input_send_timer += delta_time
        if self._input_send_timer >= 1 / 30 or self._pending_shoot or self._pending_special or self._pending_interact or self._pending_potion:
            self._input_send_timer = 0.0
            self._send_inputs()

    def _draw_char_texture(self, sprite_dir: str, x: float, y: float, size: int, facing_right: bool, alpha: int = 255):
        anims = load_character_animations(sprite_dir, fallback_size=size)
        tex = anims["idle"][0]
        if not facing_right:
            tex = tex.flip_left_right()
        arcade.draw_texture_rect(tex, arcade.LBWH(x - size / 2, y - size / 2, size, size), alpha=alpha)

    def on_draw(self):
        self.clear()
        snap = self.snapshot
        if not snap:
            self.waiting_text.draw()
            return

        mode = snap.get("view", "game")
        if mode in ("stage_summary", "end"):
            self.ui_camera.position = (SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
            self.ui_camera.use()
            meta = snap.get("meta", {})
            if mode == "stage_summary":
                self.overlay_title.text = f"¡NIVEL {meta.get('stage', 1)} COMPLETADO!"
                self.overlay_body.text = (
                    f"Salas: {meta.get('rooms_cleared', 0)}/{meta.get('total_rooms', 0)}  ·  "
                    f"Enemigos: {meta.get('stage_enemies', 0)}  ·  Cofres: {meta.get('stage_chests', 0)}"
                )
                self.overlay_sub.text = f"Oro del nivel: +{meta.get('stage_gold', 0)}g  ·  Preparando Nivel {meta.get('stage', 1) + 1}..."
            else:
                self.overlay_title.text = "DERROTA — EL EQUIPO HA CAÍDO"
                self.overlay_body.text = f"Nivel alcanzado: {meta.get('stage', 1)}  ·  Enemigos: {meta.get('enemies_defeated', 0)}"
                self.overlay_sub.text = f"Cofres: {meta.get('chests_opened', 0)}  ·  Oro ganado: {meta.get('gold_earned', 0)}g"
            self.overlay_title.draw()
            self.overlay_body.draw()
            self.overlay_sub.draw()
            self.overlay_hint.draw()
            return

        # Cámara del mundo (con shake)
        ox, oy = self.vfx.shake_offset
        self.world_camera.position = (SCREEN_WIDTH / 2 + ox, SCREEN_HEIGHT / 2 + oy)
        self.world_camera.use()

        if self._tile_room is not None:
            self._tile_room.floor_list.draw()
            self._tile_room.shadow_list.draw()
            self._tile_room.door_triggers.draw()
            self._tile_room.wall_list.draw()
            self._tile_room.decor_list.draw()

        # Cofre y Mercader
        ch = snap.get("chest")
        if ch:
            ctex = _load_or_build_chest_texture(ch["r"], ch["st"])
            arcade.draw_texture_rect(ctex, arcade.LBWH(ch["x"] - 24, ch["y"] - 24, 48, 48))

        shop_pos = snap.get("shop")
        if shop_pos:
            stex = _load_or_build_shopkeeper_texture()
            arcade.draw_texture_rect(stex, arcade.LBWH(shop_pos[0] - 28, shop_pos[1] - 28, 56, 56))
            self.shop_npc_label.x, self.shop_npc_label.y = shop_pos[0], shop_pos[1] + 34
            self.shop_npc_label.draw()
            if self._is_near_shopkeeper():
                self.shop_npc_prompt.x, self.shop_npc_prompt.y = shop_pos[0], shop_pos[1] - 40
                self.shop_npc_prompt.draw()

        # Trampas
        for cr in snap.get("crushers", []):
            tex = _get_crusher_texture(int(cr["w"]))
            arcade.draw_texture_rect(tex, arcade.LBWH(cr["x"] - cr["w"] / 2, cr["y"] - 15, cr["w"], 30))
        for ab in snap.get("aboxes", []):
            tex = _get_arrow_box_texture()
            arcade.draw_texture_rect(tex, arcade.LBWH(ab["x"] - 19, ab["y"] - 19, 38, 38))
        for ar in snap.get("arrows", []):
            tex = _get_dart_texture()
            arcade.draw_texture_rect(tex, arcade.LBWH(ar["x"] - 17, ar["y"] - 9, 34, 18), angle=ar.get("a", 0))
        for fb in snap.get("fballs", []):
            sz = int(fb.get("sz", 34))
            tex = _get_fireball_texture(sz)
            arcade.draw_texture_rect(tex, arcade.LBWH(fb["x"] - sz / 2, fb["y"] - sz / 2, sz, sz), angle=fb.get("a", 0))

        # Jefe, escudos, tentáculos, explosiones y portal
        boss = snap.get("boss")
        if boss:
            for exp in boss.get("exps", []):
                if not exp["ex"]:
                    prog = 1.0 - (exp["wt"] / 2.0)
                    arcade.draw_circle_outline(exp["x"], exp["y"], exp["r"], (255, 65, 65, 225), 2.5)
                    arcade.draw_circle_filled(exp["x"], exp["y"], exp["r"] * prog, (215, 35, 25, 120))
                else:
                    arcade.draw_circle_filled(exp["x"], exp["y"], exp["r"], (255, 95, 25, 185))

            if boss.get("rwarn", 0) > 0:
                arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (180, 18, 28, 55))
                self.boss_ray_label.text = f"¡RAYO GLOBAL EN {boss['rwarn']:.1f}s! ¡CÚBRETE DETRÁS DE UN ESCUDO!"
                self.boss_ray_label.draw()
            elif boss.get("rflash", 0) > 0:
                arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (255, 55, 45, 95))
                for pts in boss.get("bolts", []):
                    if len(pts) >= 2:
                        arcade.draw_line_strip(pts, (255, 240, 170, 235), 4)

            for z in boss.get("zones", []):
                ratio = z["d"] / max(1, z["md"])
                wst = "intact" if ratio > 0.66 else ("cracked" if ratio > 0.33 else "critical")
                tex = _get_shield_texture(wst)
                arcade.draw_texture_rect(tex, arcade.LBWH(z["x"] - 52, z["y"] - 17, 104, 34))

            for t in boss.get("tents", []):
                tex = _get_tentacle_texture(t["cc"])
                arcade.draw_texture_rect(tex, arcade.LBWH(t["x"] - 20, t["y"] - 28, 40, 56))
                ratio = max(0.0, t["hp"] / max(1, t["mhp"]))
                arcade.draw_lbwh_rectangle_filled(t["x"] - 16, t["y"] + 30, 32, 4, arcade.color.DARK_RED)
                arcade.draw_lbwh_rectangle_filled(t["x"] - 16, t["y"] + 30, 32 * ratio, 4, arcade.color.MAGENTA if t["cc"] else arcade.color.CYAN)

            for ts in boss.get("tspells", []):
                tex = _get_tentacle_spell_texture()
                arcade.draw_texture_rect(tex, arcade.LBWH(ts["x"] - 13, ts["y"] - 13, 26, 26), angle=ts.get("a", 0))

            if boss["hp"] > 0:
                self._draw_char_texture("assets/sprites/boss", boss["x"], boss["y"], 128, True)
                if boss["sh"]:
                    arcade.draw_circle_filled(boss["x"], boss["y"], 74, (45, 165, 255, 48))
                    arcade.draw_circle_outline(boss["x"], boss["y"], 74, (110, 230, 255, 230), 3)
                    self.boss_shield_label.text = f"ESCUDO ACTIVO — Destruye tentáculos ({len(boss.get('tents', []))})"
                    self.boss_shield_label.color = arcade.color.CYAN
                else:
                    self.boss_shield_label.text = f"¡VULNERABLE! ({boss.get('vt', 0):.1f}s)"
                    self.boss_shield_label.color = arcade.color.GOLD
                self.boss_shield_label.y = boss["y"] - 82
                self.boss_shield_label.draw()

                bar_w, bar_h = 380, 15
                left = SCREEN_WIDTH / 2 - bar_w / 2
                arcade.draw_lbwh_rectangle_filled(left - 6, 10, bar_w + 12, bar_h + 26, (16, 12, 22, 200))
                arcade.draw_lbwh_rectangle_filled(left, 14, bar_w, bar_h, arcade.color.DARK_RED)
                arcade.draw_lbwh_rectangle_filled(left, 14, bar_w * (boss["hp"] / max(1, boss["mhp"])), bar_h, arcade.color.DEEP_SKY_BLUE if boss["sh"] else arcade.color.GOLD)
                arcade.draw_lbwh_rectangle_outline(left, 14, bar_w, bar_h, arcade.color.WHITE, 2)
                self.boss_title_label.text = f"JEFE DEL NIVEL {snap.get('stage', 1)} — GUARDIÁN DE TABULA"
                self.boss_title_label.draw()

        portal = snap.get("portal")
        if portal:
            ptex = _get_big_portal_texture()
            arcade.draw_texture_rect(ptex, arcade.LBWH(portal["x"] - 58, portal["y"] - 31, 116, 62))
            arcade.draw_circle_outline(portal["x"], portal["y"], 68, (120, 235, 255, 160), 2)
            self.portal_label.text = f"PUERTA AL NIVEL {portal['ns']} — Todos al portal ({portal['in']}/{portal['tot']})"
            self.portal_label.draw()

        # Enemigos y proyectiles enemigos
        for e in snap.get("enemies", []):
            self._draw_char_texture(f"assets/sprites/enemies/{e['t']}", e["x"], e["y"], 50, e.get("fr", True))
            ratio = max(0.0, e["hp"] / max(1, e["mhp"]))
            arcade.draw_lbwh_rectangle_filled(e["x"] - 17, e["y"] + 28, 34, 5, arcade.color.DARK_GRAY)
            arcade.draw_lbwh_rectangle_filled(e["x"] - 17, e["y"] + 28, 34 * ratio, 5, arcade.color.RED)

        for ep in snap.get("eprojs", []):
            sz = int(ep.get("sz", 28))
            tex = _get_mage_orb_texture(sz)
            arcade.draw_texture_rect(tex, arcade.LBWH(ep["x"] - sz / 2, ep["y"] - sz / 2, sz, sz), angle=ep.get("a", 0))

        # Hechizos y rayos perforantes
        for sp in snap.get("spells", []):
            if sp.get("m"):
                tex = _get_slash_texture()
                arcade.draw_texture_rect(tex, arcade.LBWH(sp["x"] - 32, sp["y"] - 32, 64, 64), angle=sp.get("a", 0))
            else:
                tex = _get_spell_texture(tuple(sp["c"]), int(sp.get("sz", 14)))
                w = tex.width
                arcade.draw_texture_rect(tex, arcade.LBWH(sp["x"] - w / 2, sp["y"] - w / 2, w, w))

        for bm in snap.get("beams", []):
            arcade.draw_line(bm["x1"], bm["y1"], bm["x2"], bm["y2"], (80, 220, 255, 140), 22)
            arcade.draw_line(bm["x1"], bm["y1"], bm["x2"], bm["y2"], (255, 240, 80, 250), 6)
            arcade.draw_line(bm["x1"], bm["y1"], bm["x2"], bm["y2"], (255, 255, 255, 240), 2.5)

        # Compañeros y jugadores
        for cp in snap.get("comps", []):
            self._draw_char_texture("assets/sprites/companion/gato_naturaleza", cp["x"], cp["y"], 38, cp.get("fr", True))

        mirror_players = [_MirrorPlayer(p) for p in snap.get("players", [])]
        for idx, p in enumerate(snap.get("players", [])):
            alpha = 255 if p["hp"] > 0 else 80
            self._draw_char_texture(f"assets/sprites/players/{p['el']}", p["x"], p["y"], 54, p.get("fr", True), alpha=alpha)
            if p.get("sh"):
                arcade.draw_circle_filled(p["x"], p["y"], 32, (75, 195, 255, 62))
                arcade.draw_circle_outline(p["x"], p["y"], 32, (140, 235, 255, 235), 3)
            # Barra de vida + pociones sobre personaje
            left = p["x"] - 20
            bottom = p["y"] + 35
            ratio = max(0.0, p["hp"] / max(1, p["mhp"]))
            arcade.draw_lbwh_rectangle_filled(left, bottom, 40, 6, arcade.color.DARK_RED)
            arcade.draw_lbwh_rectangle_filled(left, bottom, 40 * ratio, 6, arcade.color.GOLD if p.get("sh") else arcade.color.CYAN)
            for pi in range(p.get("pot", 0)):
                arcade.draw_circle_filled(left + 46 + pi * 7, bottom + 3, 3.0, arcade.color.CRIMSON)
            if idx < len(self.player_labels):
                lbl = self.player_labels[idx]
                lbl.text = f"P{p['id']}*" if p["id"] == self.my_pid else f"P{p['id']}"
                lbl.x, lbl.y = p["x"], bottom + 10
                lbl.draw()

        self.vfx.draw()

        # UI fija (HUD + Minimapa + Banners + Tienda inline)
        self.ui_camera.position = (SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        self.ui_camera.use()
        if self.hud and mirror_players:
            md = _MirrorDungeon(snap)
            self.hud.draw(mirror_players, md, len(snap.get("enemies", [])))
        self.reward_banner.draw()
        self.stage_welcome.draw()

        if self.shop_open:
            self._draw_inline_shop(mirror_players)

    def _draw_inline_shop(self, mirror_players: list[_MirrorPlayer]):
        me = next((p for p in mirror_players if p.player_id == self.my_pid), None)
        if me is None:
            return
        arcade.draw_lbwh_rectangle_filled(110, 56, SCREEN_WIDTH - 220, SCREEN_HEIGHT - 112, (20, 16, 32, 240))
        arcade.draw_lbwh_rectangle_outline(110, 56, SCREEN_WIDTH - 220, SCREEN_HEIGHT - 112, arcade.color.GOLD, 2)
        self.shop_title.draw()
        self.shop_stats.text = f"P{me.player_id} ({me.element.upper()}) · HP {me.hp}/{me.max_hp} · DMG {me.damage} · Pociones {me.potions}/{MAX_POTIONS} · Oro: {me.gold}g"
        self.shop_stats.draw()

        for i, up in enumerate(SHOP_UPGRADES):
            row = self.shop_rows[i]
            rx, ry, rw, rh = row["rect"]
            sel = i == self.shop_selected
            cost = me.get_upgrade_cost(up)
            can_buy = cost is not None and me.gold >= cost
            arcade.draw_lbwh_rectangle_filled(rx, ry, rw, rh, (58, 50, 82) if sel else (34, 30, 48))
            arcade.draw_lbwh_rectangle_outline(rx, ry, rw, rh, arcade.color.GOLD if sel else arcade.color.DIM_GRAY, 2 if sel else 1)
            row["name"].draw()
            row["desc"].draw()
            if up["id"] == "heal":
                row["lvl"].text = f"Inv {me.potions}/{MAX_POTIONS} · Nv {me.potions_bought_this_stage}/{MAX_POTIONS_PER_STAGE}"
            else:
                lvl = me.get_upgrade_level(up["id"])
                row["lvl"].text = "MÁX" if lvl >= len(up["costs"]) else f"Nv {lvl}/{len(up['costs'])}"
            row["lvl"].draw()
            row["cost"].text = ("LLENO" if me.potions >= MAX_POTIONS else "LÍMITE") if (cost is None and up["id"] == "heal") else ("LISTO" if cost is None else f"{cost}g")
            row["cost"].color = arcade.color.GOLD if can_buy else arcade.color.INDIAN_RED
            row["cost"].draw()

        if self.shop_feedback_timer > 0 and self.shop_feedback:
            self.shop_fb_label.text = self.shop_feedback
            self.shop_fb_label.color = arcade.color.LIME_GREEN if self.shop_feedback_ok else arcade.color.ORANGE_RED
            self.shop_fb_label.draw()
        self.shop_hint.draw()

    def on_mouse_motion(self, x, y, dx, dy):
        self.mouse_x = x
        self.mouse_y = y

    def on_mouse_press(self, x, y, button, modifiers):
        if self.shop_open:
            if button == arcade.MOUSE_BUTTON_LEFT:
                for i, row in enumerate(self.shop_rows):
                    rx, ry, rw, rh = row["rect"]
                    if rx <= x <= rx + rw and ry <= y <= ry + rh:
                        self.shop_selected = i
                        self.client.send({"type": "shop_buy", "upgrade_id": SHOP_UPGRADES[i]["id"]})
                        return
            return
        if button == arcade.MOUSE_BUTTON_LEFT:
            self._pending_shoot = True
        elif button == arcade.MOUSE_BUTTON_RIGHT:
            self._pending_special = True

    def on_key_press(self, key, modifiers):
        self.keys_pressed.add(key)

        if self.shop_open:
            if key == arcade.key.ESCAPE:
                self.shop_open = False
            elif key in (arcade.key.W, arcade.key.UP):
                self.shop_selected = (self.shop_selected - 1) % len(SHOP_UPGRADES)
            elif key in (arcade.key.S, arcade.key.DOWN):
                self.shop_selected = (self.shop_selected + 1) % len(SHOP_UPGRADES)
            elif key in (arcade.key.ENTER, arcade.key.SPACE, arcade.key.E):
                self.client.send({"type": "shop_buy", "upgrade_id": SHOP_UPGRADES[self.shop_selected]["id"]})
            return

        if key == arcade.key.ESCAPE:
            self.client.close()
            audio.stop_music()
            from src.views.menu_view import MainMenuView
            self.window.show_view(MainMenuView(self.controllers))
        elif key == arcade.key.M:
            audio.toggle_mute()
        elif key == arcade.key.SPACE:
            self._pending_special = True
        elif key == arcade.key.Q:
            self._pending_potion = True
        elif key == arcade.key.E:
            if self._is_near_shopkeeper():
                self.shop_open = True
                self.keys_pressed.clear()
            else:
                self._pending_interact = True

    def on_key_release(self, key, modifiers):
        self.keys_pressed.discard(key)
