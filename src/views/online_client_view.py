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
    PLAQUE_INTERACT_RADIUS,
    get_stage_boss_info,
)
from src.dungeon.room import Room
from src.dungeon.plaque import get_lore_plaque_texture
from src.dungeon.mnemosiel import (
    get_mnemosiel_texture,
    get_oblivion_rift_texture,
    get_soul_fragment_texture,
)
from src.dungeon.labyrinth import get_corrupted_spirit_texture
from src.dungeon.traps import (
    _get_crusher_texture,
    _get_arrow_box_texture,
    _get_dart_texture,
    _get_fireball_texture,
    draw_rotating_firebar,
)
from src.entities.boss import (
    _get_shield_texture,
    _get_tentacle_texture,
    _get_tentacle_spell_texture,
    _get_big_portal_texture,
)
from src.entities.bosses.umbrael import get_eclipse_orb_texture
from src.entities.bosses.cineris import get_nova_ember_texture
from src.entities.bosses.aion import (
    PAD_COORDS,
    PAD_RADIUS,
    CENTER_X,
    CENTER_Y,
    ORBIT_RX,
    ORBIT_RY,
    draw_arrow_icon,
    get_loop_door_texture,
)
from src.entities.bosses.nomos import get_quasar_bolt_texture, draw_wide_beam_quad
from src.entities.bosses.nihil import get_void_orb_texture, BlackHoleHazard
from src.entities.bosses.aporia import get_doubt_orb_texture, get_paradox_shard_texture
from src.entities.bosses.tabula import get_singularity_orb_texture, get_memory_fragment_texture, TabulaEncounter
from src.entities.enemy import _get_mage_orb_texture
from src.entities.enemies import (
    CUSTOM_ENEMY_TYPES,
    get_custom_enemy_texture,
    draw_enemy_telegraph_from_net,
)
from src.entities.spell import _get_spell_texture, _get_slash_texture
from src.entities.treasure import (
    _load_or_build_chest_texture,
    _load_or_build_shopkeeper_texture,
    RewardBanner,
)
from src.entities.relics import RELIC_CATALOG, get_relic_texture
from src.controls import controls
from src.graphics.animation import load_character_animations
from src.graphics.hud import GameHUD, StageWelcomeOverlay, LorePlaqueOverlay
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
        self.active_relic_id = d.get("ar")
        self.active_relic_timer = float(d.get("at", 0.0))
        self.active_relic_cooldown = float(d.get("acd", 4.0))
        self.passive_relics = list(d.get("pr", []))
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
        self.room_type = r.get("rt", "boss" if r["b"] else "normal")
        self.trap_configs = [1] if r["t"] else []
        self.shopkeeper = True if r["s"] else None
        self.chest = None
        if r.get("ch"):
            self.chest = type("Ch", (), {"is_opened": r["ch"] == "opened"})()


class _MirrorDungeon:
    def __init__(self, snap: dict):
        self.stage = snap.get("stage", 1)
        self.is_labyrinth = bool(snap.get("lab", False))
        souls = snap.get("souls", [0, 4])
        self.souls_collected = souls[0]
        self.total_souls = souls[1]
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
        self._pending_relic = False
        self._input_send_timer = 0.0

        self.snapshot: dict | None = None
        self._room_sig = None
        self._tile_room: Room | None = None

        self.vfx = VFXManager()
        self.reward_banner = RewardBanner()
        self.stage_welcome = StageWelcomeOverlay()
        self.lore_plaque_overlay = LorePlaqueOverlay()
        self.hud: GameHUD | None = None
        self._hud_player_count = 0

        self.world_camera = arcade.camera.Camera2D()
        self.ui_camera = arcade.camera.Camera2D()
        self.cam_x = SCREEN_WIDTH / 2.0
        self.cam_y = SCREEN_HEIGHT / 2.0
        self._last_room_coords = None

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
        self.plaque_tag_label = arcade.Text("PLACA", 0, 0, arcade.color.GOLD, 8, anchor_x="center", bold=True)
        self.plaque_prompt_label = arcade.Text("", 0, 0, arcade.color.GOLD, 10, anchor_x="center", bold=True)
        self.mnemo_tag_label = arcade.Text("MNEMOSIEL", 0, 0, (150, 220, 255), 9, anchor_x="center", bold=True)
        self.rift_tag_label = arcade.Text("", 0, 0, (165, 195, 255), 9, anchor_x="center", bold=True)
        self.soul_tag_label = arcade.Text("FRAGMENTO DE ALMA", 0, 0, (140, 240, 255), 8, anchor_x="center", bold=True)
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

    def _is_near_plaque(self) -> bool:
        if not self.snapshot or not self.snapshot.get("plaque"):
            return False
        me = self._get_my_player_dict()
        if not me or me["hp"] <= 0:
            return False
        px, py = self.snapshot["plaque"]
        return math.hypot(me["x"] - px, me["y"] - py) <= PLAQUE_INTERACT_RADIUS

    def _compute_camera_target(self) -> tuple[float, float]:
        half_w = SCREEN_WIDTH / 2.0
        half_h = SCREEN_HEIGHT / 2.0
        if self._tile_room is None:
            return half_w, half_h
        max_cx = max(half_w, self._tile_room.pixel_width - half_w)
        max_cy = max(half_h, self._tile_room.pixel_height - half_h)
        if max_cx <= half_w + 1.0 and max_cy <= half_h + 1.0:
            return half_w, half_h
        me = self._get_my_player_dict()
        if me and me.get("hp", 0) > 0:
            fx, fy = float(me["x"]), float(me["y"])
        elif self.snapshot:
            alive = [p for p in self.snapshot.get("players", []) if p.get("hp", 0) > 0]
            if alive:
                fx = sum(float(p["x"]) for p in alive) / len(alive)
                fy = sum(float(p["y"]) for p in alive) / len(alive)
            else:
                return half_w, half_h
        else:
            return half_w, half_h
        return max(half_w, min(max_cx, fx)), max(half_h, min(max_cy, fy))

    def _rebuild_room_if_needed(self, snap: dict):
        rm = snap.get("rm")
        if not rm:
            return
        cols = int(rm.get("cols", 20))
        rows = int(rm.get("rows", 11))
        room_type = rm.get("rt", "boss" if rm.get("boss") else "normal")
        rc = tuple(snap.get("rc", (0, 0)))
        sig = (
            snap.get("stage"),
            rc,
            tuple(sorted(rm.get("doors", []))),
            rm.get("cl"),
            rm.get("bdir"),
            rm.get("lab", False),
            cols,
            rows,
            room_type,
        )
        if sig == self._room_sig and self._tile_room is not None:
            return
        room_changed = (rc != self._last_room_coords)
        self._last_room_coords = rc
        self._room_sig = sig
        self._tile_room = Room(
            coords=rc,
            doors=set(rm.get("doors", [])),
            enemy_spawns=[] if rm.get("cl") else [(0, 0)],
            pillars=[tuple(p) for p in rm.get("pillars", [])],
            is_boss_room=rm.get("boss", False),
            boss_door_dir=rm.get("bdir"),
            stage=snap.get("stage", 1),
            is_labyrinth_room=rm.get("lab", False),
            grid_cols=cols,
            grid_rows=rows,
            room_type=room_type,
        )
        if rm.get("cl"):
            self._tile_room.unlock_doors()
        if room_changed:
            self.cam_x, self.cam_y = self._compute_camera_target()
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
        if self.shop_open or self.lore_plaque_overlay.is_open or self.stage_welcome.is_active:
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
                if getattr(ctrl, "rightshoulder", False) or getattr(ctrl, "leftshoulder", False):
                    self._pending_relic = True

        aim_wx = self.cam_x - SCREEN_WIDTH / 2.0 + self.mouse_x
        aim_wy = self.cam_y - SCREEN_HEIGHT / 2.0 + self.mouse_y
        payload = {
            "type": "input",
            "dx": round(dx, 2),
            "dy": round(dy, 2),
            "ax": round(aim_wx, 1),
            "ay": round(aim_wy, 1),
            "sh": self._pending_shoot,
            "sp": self._pending_special,
            "it": self._pending_interact,
            "pt": self._pending_potion,
            "rl": self._pending_relic,
        }
        self._pending_shoot = False
        self._pending_special = False
        self._pending_interact = False
        self._pending_potion = False
        self._pending_relic = False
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

        # Seguimiento suave de cámara para salas grandes/largas
        tx, ty = self._compute_camera_target()
        cam_lerp = min(1.0, delta_time * 9.0)
        self.cam_x += (tx - self.cam_x) * cam_lerp
        self.cam_y += (ty - self.cam_y) * cam_lerp

        self._input_send_timer += delta_time
        if self._input_send_timer >= 1 / 30 or self._pending_shoot or self._pending_special or self._pending_interact or self._pending_potion or self._pending_relic:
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
                if meta.get("victory"):
                    self.overlay_title.text = "¡VICTORIA FINAL! LA TUMBA DE TABULA CONQUISTADA"
                    self.overlay_title.color = arcade.color.GOLD
                    self.overlay_body.text = f"¡Superaste las 7 pruebas!  ·  Enemigos: {meta.get('enemies_defeated', 0)}"
                else:
                    self.overlay_title.text = "DERROTA — EL EQUIPO HA CAÍDO"
                    self.overlay_title.color = arcade.color.RED_ORANGE
                    self.overlay_body.text = f"Nivel alcanzado: {meta.get('stage', 1)}  ·  Enemigos: {meta.get('enemies_defeated', 0)}"
                self.overlay_sub.text = f"Cofres: {meta.get('chests_opened', 0)}  ·  Oro ganado: {meta.get('gold_earned', 0)}g"
            self.overlay_title.draw()
            self.overlay_body.draw()
            self.overlay_sub.draw()
            self.overlay_hint.draw()
            return

        # Cámara del mundo (sigue al jugador local en salas grandes + screen shake)
        if hasattr(self.window, "apply_viewport_to_camera"):
            self.window.apply_viewport_to_camera(self.world_camera)
            self.window.apply_viewport_to_camera(self.ui_camera)
        ox, oy = self.vfx.shake_offset
        self.world_camera.position = (self.cam_x + ox, self.cam_y + oy)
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

        plaque_pos = snap.get("plaque")
        if plaque_pos:
            st = snap.get("stage", 1)
            binfo = get_stage_boss_info(st)
            accent = tuple(binfo["door_accent"])
            ptex = get_lore_plaque_texture(st)
            arcade.draw_texture_rect(ptex, arcade.LBWH(plaque_pos[0] - 20, plaque_pos[1] - 24, 40, 48))
            self.plaque_tag_label.x, self.plaque_tag_label.y = plaque_pos[0], plaque_pos[1] + 28
            self.plaque_tag_label.color = accent
            self.plaque_tag_label.draw()
            if self._is_near_plaque():
                self.plaque_prompt_label.text = f"[E / X] Leer placa: {binfo['boss_name']}"
                self.plaque_prompt_label.color = accent
                self.plaque_prompt_label.x, self.plaque_prompt_label.y = plaque_pos[0], plaque_pos[1] - 34
                self.plaque_prompt_label.draw()

        mnemo = snap.get("mnemo")
        if mnemo:
            mtex = get_mnemosiel_texture(bool(mnemo[2]))
            arcade.draw_texture_rect(mtex, arcade.LBWH(mnemo[0] - 32, mnemo[1] - 34, 64, 68))
            self.mnemo_tag_label.x, self.mnemo_tag_label.y = mnemo[0], mnemo[1] + 38
            self.mnemo_tag_label.color = arcade.color.GOLD if mnemo[2] else (150, 220, 255)
            self.mnemo_tag_label.draw()

        rift = snap.get("rift")
        if rift:
            rtex = get_oblivion_rift_texture(bool(rift[2]))
            arcade.draw_texture_rect(rtex, arcade.LBWH(rift[0] - 29, rift[1] - 33, 58, 66))
            self.rift_tag_label.text = "REGRESAR AL STAGE 7" if rift[2] else "LABERINTO DEL OLVIDO"
            self.rift_tag_label.color = arcade.color.GOLD if rift[2] else (165, 195, 255)
            self.rift_tag_label.x, self.rift_tag_label.y = rift[0], rift[1] + 38
            self.rift_tag_label.draw()

        soul = snap.get("soul")
        if soul:
            stex = get_soul_fragment_texture(bool(soul[2]))
            arcade.draw_texture_rect(stex, arcade.LBWH(soul[0] - 20, soul[1] - 22, 40, 44))
            self.soul_tag_label.x, self.soul_tag_label.y = soul[0], soul[1] + 28
            self.soul_tag_label.draw()

        # Reliquias tiradas en el suelo + clones de la Capa del Eclipse
        for rp in snap.get("relics", []):
            rid = rp.get("id")
            if rid in RELIC_CATALOG:
                rtex = get_relic_texture(rid)
                col = RELIC_CATALOG[rid]["color"]
                arcade.draw_circle_outline(rp["x"], rp["y"], 22, (col[0], col[1], col[2], 185), 2.0)
                arcade.draw_texture_rect(rtex, arcade.LBWH(rp["x"] - 20, rp["y"] - 20, 40, 40))
        for dc in snap.get("decoys", []):
            r = 22.0 + (1.0 - max(0.0, float(dc.get("r", 0.5)))) * 34.0
            arcade.draw_circle_filled(dc["x"], dc["y"], 22, (72, 46, 132, 165))
            arcade.draw_circle_outline(dc["x"], dc["y"], r, (236, 194, 82, 225), 2.5)
        for b in snap.get("rblasts", []):
            prog = max(0.0, min(1.0, float(b.get("p", 0.5))))
            rad = 28.0 + prog * (float(b.get("r", 195.0)) - 28.0)
            fade = max(0.0, 1.0 - prog)
            c = b.get("c", [255, 125, 42])
            arcade.draw_circle_filled(b["x"], b["y"], rad, (c[0], c[1], c[2], int(115 * fade)))
            arcade.draw_circle_outline(b["x"], b["y"], rad, (255, 235, 130, int(245 * fade)), max(2.5, 9.0 * fade))

        # Trampas
        for cr in snap.get("crushers", []):
            tex = _get_crusher_texture(int(cr["w"]))
            arcade.draw_texture_rect(tex, arcade.LBWH(cr["x"] - cr["w"] / 2, cr["y"] - 19, cr["w"], 38))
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
        for fbar in snap.get("fbars", []):
            draw_rotating_firebar(
                fbar["x"],
                fbar["y"],
                float(fbar.get("a", 0.0)),
                int(fbar.get("n", 6)),
                float(fbar.get("sp", 24.0)),
                int(fbar.get("ar", 1)),
                float(fbar.get("os", 0.0)),
            )

        # Jefe, escudos, tentáculos, explosiones y portal
        boss = snap.get("boss")
        if boss:
            bkind = boss.get("kind", "legacy")
            if bkind == "umbrael":
                uphase = boss.get("phase", "solo")
                b_accent = tuple(boss.get("col", (236, 194, 82)))
                if uphase == "split":
                    arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (16, 10, 32, 48))
                elif uphase == "reuniting":
                    arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (120, 22, 36, 75))
                    ox, oy = boss.get("ox", SCREEN_WIDTH / 2), boss.get("oy", SCREEN_HEIGHT / 2)
                    for b in boss.get("bodies", []):
                        arcade.draw_line(b["x"], b["y"], ox, oy, (255, 130, 80, 210), 4)
                    arcade.draw_circle_outline(ox, oy, 74, (255, 110, 65, 220), 3.5)
                elif boss.get("eflash", 0) > 0:
                    arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (20, 12, 40, int(120 * min(1.0, boss["eflash"] / 0.7))))

                if boss.get("sw", 0) > 0:
                    swd = max(0.01, boss.get("swd", 0.65))
                    t = 1.0 - (boss["sw"] / swd)
                    swo = boss.get("swo", [SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2])
                    rad = 45.0 + t * 980.0
                    arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (255, 85, 45, int(90 * (1.0 - t))))
                    arcade.draw_circle_outline(swo[0], swo[1], rad, (255, 165, 70, int(245 * (1.0 - t))), max(3.0, 18.0 * (1.0 - t)))

                for b in boss.get("bodies", []):
                    if b.get("sh", True):
                        arcade.draw_ellipse_filled(b["x"], b["y"] - 46, 86, 24, (8, 5, 16, 170))
                        arcade.draw_ellipse_outline(b["x"], b["y"] - 46, 88, 26, (58, 42, 102, 95), 1.5)
                for b in boss.get("bodies", []):
                    self._draw_char_texture("assets/sprites/boss", b["x"], b["y"], 112, b.get("fr", True), alpha=int(b.get("a", 255)))
                    if b.get("fl"):
                        arcade.draw_circle_outline(b["x"], b["y"], 50, (170, 145, 255, 80), 1.5)
                    if uphase == "split":
                        bw, bh = 76, 7
                        bl = b["x"] - bw / 2
                        bb = b["y"] + 56 + 8
                        br = max(0.0, min(1.0, b.get("hp", 1) / max(1, b.get("mhp", 1))))
                        arcade.draw_lbwh_rectangle_filled(bl - 2, bb - 2, bw + 4, bh + 4, (14, 10, 22, 215))
                        arcade.draw_lbwh_rectangle_filled(bl, bb, bw, bh, arcade.color.DARK_RED)
                        if br > 0:
                            arcade.draw_lbwh_rectangle_filled(bl, bb, bw * br, bh, b_accent)
                        arcade.draw_lbwh_rectangle_outline(bl, bb, bw, bh, (240, 232, 255, 220), 1.2)

                otex = get_eclipse_orb_texture()
                for orb in boss.get("orbs", []):
                    arcade.draw_texture_rect(otex, arcade.LBWH(orb["x"] - 14, orb["y"] - 14, 28, 28), angle=orb.get("a", 0))

                if boss["hp"] > 0:
                    bar_w, bar_h = 420, 15
                    left = SCREEN_WIDTH / 2 - bar_w / 2
                    arcade.draw_lbwh_rectangle_filled(left - 6, 10, bar_w + 12, bar_h + 26, (16, 12, 22, 215))
                    if uphase in ("split", "reuniting"):
                        pt = boss.get("pt", 0.0)
                        sdur = max(0.1, boss.get("sdur", 14.0))
                        t_ratio = max(0.0, min(1.0, pt / sdur)) if uphase == "split" else 0.0
                        arcade.draw_lbwh_rectangle_filled(left, 14, bar_w, bar_h, (42, 22, 58))
                        if t_ratio > 0:
                            arcade.draw_lbwh_rectangle_filled(left, 14, bar_w * t_ratio, bar_h, arcade.color.ORANGE_RED if pt <= 4.0 else (175, 110, 255))
                        arcade.draw_lbwh_rectangle_outline(left, 14, bar_w, bar_h, arcade.color.ORANGE_RED if pt <= 4.0 else b_accent, 2)
                        self.boss_title_label.text = (
                            f"ECLIPSE ACTIVO — REUNIÓN Y ONDA EXPLOSIVA EN {pt:.1f}s"
                            if uphase == "split"
                            else "¡LAS SOMBRAS SE REÚNEN — IMPACTO INMINENTE!"
                        )
                        self.boss_title_label.color = arcade.color.ORANGE_RED if (uphase == "reuniting" or pt <= 4.0) else b_accent
                    else:
                        arcade.draw_lbwh_rectangle_filled(left, 14, bar_w, bar_h, arcade.color.DARK_RED)
                        arcade.draw_lbwh_rectangle_filled(left, 14, bar_w * (boss["hp"] / max(1, boss["mhp"])), bar_h, b_accent)
                        arcade.draw_lbwh_rectangle_outline(left, 14, bar_w, bar_h, arcade.color.WHITE, 2)
                        self.boss_title_label.text = boss.get("title", "STAGE 1 — UMBRAEL, EL ECLIPSE DE LA CAVERNA")
                        self.boss_title_label.color = b_accent
                    self.boss_title_label.draw()
            elif bkind == "cineris":
                cmode = boss.get("mode", "red")
                b_accent = tuple(boss.get("col", (255, 146, 56)))
                for z in boss.get("zones", []):
                    zp = z.get("p", 0.5)
                    zr = z.get("r", 64.0)
                    st = z.get("st", "warn")
                    if st == "safe":
                        arcade.draw_circle_filled(z["x"], z["y"], zr, (34, 130, 225, 72))
                        arcade.draw_circle_filled(z["x"], z["y"], zr * 0.72, (72, 185, 255, 58))
                        arcade.draw_circle_outline(z["x"], z["y"], zr, (115, 225, 255, 215), 2.5)
                    elif st == "warn":
                        arcade.draw_circle_filled(z["x"], z["y"], zr * zp, (255, 165, 35, int(45 + 85 * zp)))
                        arcade.draw_circle_outline(z["x"], z["y"], zr, (255, 215, 75, 240), 2.8)
                    elif st == "burn":
                        arcade.draw_circle_filled(z["x"], z["y"], zr, (210, 28, 18, 150))
                        arcade.draw_circle_filled(z["x"], z["y"], zr * 0.68, (255, 92, 24, 145))
                        arcade.draw_circle_outline(z["x"], z["y"], zr, (255, 160, 55, 240), 2.8)
                    else:
                        alpha = int(125 * zp)
                        arcade.draw_circle_filled(z["x"], z["y"], zr, (65, 175, 245, alpha))
                        arcade.draw_circle_outline(z["x"], z["y"], zr, (130, 225, 255, alpha), 1.8)

                if boss.get("nr", 0) > 0:
                    nrd = max(0.01, boss.get("nrd", 0.6))
                    t = 1.0 - (boss["nr"] / nrd)
                    no = boss.get("no", [SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2])
                    rad = 45.0 + t * 520.0
                    a = int(230 * (1.0 - t))
                    arcade.draw_circle_outline(no[0], no[1], rad, (255, 156, 52, a), max(2.0, 12.0 * (1.0 - t)))

                if boss["hp"] > 0:
                    bx, by = boss["x"], boss["y"]
                    arcade.draw_ellipse_filled(bx, by - 48, 92, 26, (10, 6, 12, 160))
                    if cmode == "red":
                        arcade.draw_circle_filled(bx, by, 66, (255, 92, 28, 42))
                        arcade.draw_circle_outline(bx, by, 66, (255, 148, 56, 225), 3.0)
                    elif cmode == "nova":
                        arcade.draw_circle_filled(bx, by, 58, (255, 210, 90, 150))
                        arcade.draw_circle_outline(bx, by, 72, (255, 240, 180, 245), 4.0)
                    else:
                        arcade.draw_circle_filled(bx, by, 60, (70, 195, 255, 42))
                        arcade.draw_circle_outline(bx, by, 60, (125, 232, 255, 230), 2.5)
                    self._draw_char_texture("assets/sprites/boss", bx, by, 120, boss.get("fr", True))

                for orb in boss.get("orbs", []):
                    otex = get_nova_ember_texture(orb.get("k", "red"))
                    arcade.draw_texture_rect(otex, arcade.LBWH(orb["x"] - 13, orb["y"] - 13, 26, 26), angle=orb.get("a", 0))

                if boss["hp"] > 0:
                    bar_w, bar_h = 420, 15
                    left = SCREEN_WIDTH / 2 - bar_w / 2
                    bar_col = (105, 225, 255) if cmode == "blue" else b_accent
                    arcade.draw_lbwh_rectangle_filled(left - 6, 10, bar_w + 12, bar_h + 26, (16, 12, 22, 215))
                    arcade.draw_lbwh_rectangle_filled(left, 14, bar_w, bar_h, arcade.color.DARK_RED)
                    arcade.draw_lbwh_rectangle_filled(left, 14, bar_w * (boss["hp"] / max(1, boss["mhp"])), bar_h, bar_col)
                    arcade.draw_lbwh_rectangle_outline(left, 14, bar_w, bar_h, arcade.color.WHITE, 2)
                    self.boss_title_label.text = boss.get("title", "STAGE 2 — CINERIS, LA NOVA DEL DEVENIR")
                    self.boss_title_label.color = bar_col
                    self.boss_title_label.draw()
            elif bkind == "aion":
                aphase = boss.get("phase", "preview")
                b_accent = tuple(boss.get("col", (96, 236, 245)))
                seq = boss.get("seq", [])
                step_i = boss.get("step", 0)
                active_dir = seq[step_i] if (aphase == "dance" and step_i < len(seq)) else None

                if aphase != "loop_door":
                    if boss.get("orb"):
                        arcade.draw_ellipse_outline(CENTER_X, CENTER_Y, ORBIT_RX * 2.0, ORBIT_RY * 2.0, (96, 236, 245, 55), 2.0)
                    pads_map = boss.get("pads") or PAD_COORDS
                    for direction, (px, py) in pads_map.items():
                        if direction == active_dir and boss.get("ok"):
                            fill = (32, 138, 86, 120)
                            border = arcade.color.LIME_GREEN
                            acol = arcade.color.LIME_GREEN
                        else:
                            fill = (24, 58, 76, 85)
                            border = (96, 210, 230, 190)
                            acol = (150, 236, 248, 215)
                        arcade.draw_circle_filled(px, py, PAD_RADIUS, fill)
                        arcade.draw_circle_outline(px, py, PAD_RADIUS, border, 2.5)
                        draw_arrow_icon(px, py, direction, 18.0, acol)

                    bx, by = boss["x"], boss["y"]
                    pa = boss.get("pa", 0.0)
                    for k in (0, 1):
                        ang = pa + k * math.pi
                        arcade.draw_line(bx, by, bx + math.cos(ang) * 460.0, by + math.sin(ang) * 460.0, (96, 236, 245, 38), 10)
                    if boss.get("pf", 0) > 0:
                        r = min(1.0, boss["pf"] / 0.48)
                        arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (85, 225, 245, int(110 * r)))

                    arcade.draw_ellipse_filled(bx, by - 44, 82, 22, (8, 16, 24, 155))
                    self._draw_char_texture("assets/sprites/boss", bx, by, 108, True)
                    if aphase != "vulnerable":
                        arcade.draw_circle_filled(bx, by, 62, (50, 195, 225, 42))
                        arcade.draw_circle_outline(bx, by, 62, (125, 245, 255, 225), 3.0)

                    # Panel de flechas en la pared norte
                    if seq:
                        slot_w, gap = 50, 10
                        total_w = len(seq) * slot_w + (len(seq) - 1) * gap
                        panel_w, panel_h = max(310, total_w + 48), 56
                        pleft, pbot = SCREEN_WIDTH / 2.0 - panel_w / 2.0, 434.0
                        arcade.draw_lbwh_rectangle_filled(pleft, pbot, panel_w, panel_h, (14, 24, 34, 232))
                        arcade.draw_lbwh_rectangle_outline(pleft, pbot, panel_w, panel_h, b_accent, 2.2)
                        start_x = SCREEN_WIDTH / 2.0 - total_w / 2.0 + slot_w / 2.0
                        cy = pbot + 21.0
                        for idx, d in enumerate(seq):
                            cx = start_x + idx * (slot_w + gap)
                            is_done = (aphase == "vulnerable") or (aphase == "dance" and idx < step_i)
                            is_act = (aphase == "dance" and idx == step_i)
                            bc = arcade.color.LIME_GREEN if is_done else (arcade.color.GOLD if is_act else (85, 165, 185, 200))
                            ac = arcade.color.LIME_GREEN if is_done else (arcade.color.GOLD if is_act else (145, 235, 245, 230))
                            arcade.draw_lbwh_rectangle_filled(cx - 21, cy - 15, 42, 30, (24, 78, 52, 235) if is_done else (22, 34, 48, 225))
                            arcade.draw_lbwh_rectangle_outline(cx - 21, cy - 15, 42, 30, bc, 2.4 if is_act else 1.4)
                            draw_arrow_icon(cx, cy, d, 11.5 if is_act else 9.5, ac)
                            if is_act:
                                tr = max(0.0, min(1.0, boss.get("pt", 0) / max(0.01, boss.get("sdur", 2.0))))
                                arcade.draw_lbwh_rectangle_filled(cx - 21, cy - 19, 42 * tr, 3.5, arcade.color.RED_ORANGE if tr < 0.3 else arcade.color.GOLD)
                else:
                    ld = boss.get("ld", [SCREEN_WIDTH / 2, SCREEN_HEIGHT - 68, 0, 1])
                    ltex = get_loop_door_texture()
                    arcade.draw_texture_rect(ltex, arcade.LBWH(ld[0] - 55, ld[1] - 28, 110, 56))
                    arcade.draw_circle_outline(ld[0], ld[1], 62, (96, 236, 245, 190), 2.5)
                    self.portal_label.text = f"PUERTA DEL RETORNO — Ciclo {boss.get('loop', 1)}/{boss.get('tloops', 7)} · Entrar ({ld[2]}/{ld[3]})"
                    self.portal_label.draw()

                if boss.get("ltf", 0) > 0:
                    arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (195, 248, 255, int(190 * min(1.0, boss["ltf"] / 0.85))))

                bar_w, bar_h = 420, 15
                left = SCREEN_WIDTH / 2 - bar_w / 2
                arcade.draw_lbwh_rectangle_filled(left - 6, 10, bar_w + 12, bar_h + 26, (16, 12, 22, 215))
                arcade.draw_lbwh_rectangle_filled(left, 14, bar_w, bar_h, arcade.color.DARK_RED)
                if aphase != "loop_door":
                    arcade.draw_lbwh_rectangle_filled(left, 14, bar_w * (boss["hp"] / max(1, boss["mhp"])), bar_h, arcade.color.GOLD if aphase == "vulnerable" else b_accent)
                arcade.draw_lbwh_rectangle_outline(left, 14, bar_w, bar_h, arcade.color.WHITE, 2)
                self.boss_title_label.text = boss.get("title", "STAGE 3 — AIÓN, EL PÚLSAR DEL RETORNO")
                self.boss_title_label.color = b_accent
                self.boss_title_label.draw()
            elif bkind == "nomos":
                nphase = boss.get("phase", "evade")
                b_accent = tuple(boss.get("col", (255, 224, 96)))
                bx, by = boss["x"], boss["y"]
                rays = boss.get("rays", [[bx, 40.0]])
                hw = boss.get("hw", 66.0)

                for ax, ay, ar in boss.get("afs", []):
                    arcade.draw_circle_filled(ax, ay, 38.0 * ar + 10.0, (255, 215, 80, int(95 * ar)))

                if nphase == "aiming":
                    locked = boss.get("rl", False)
                    ecol = (255, 90, 50, 240) if locked else (255, 230, 110, 225)
                    for ex, ey in rays:
                        draw_wide_beam_quad(bx, by, ex, ey, hw, (255, 65, 35, 95) if locked else (255, 200, 60, 75))
                        dx, dy = ex - bx, ey - by
                        dist = math.hypot(dx, dy) or 1.0
                        nx, ny = -dy / dist * hw, dx / dist * hw
                        arcade.draw_line(bx + nx, by + ny, ex + nx, ey + ny, ecol, 3.0)
                        arcade.draw_line(bx - nx, by - ny, ex - nx, ey - ny, ecol, 3.0)
                        arcade.draw_line(bx, by, ex, ey, (255, 255, 220, 200), 2.5)
                    rtxt = "4 RAYOS MÓVILES" if len(rays) >= 4 else ("3 RAYOS CUÁSAR" if len(rays) == 3 else "RAYO CUÁSAR")
                    self.boss_ray_label.text = (
                        f"¡{rtxt} FIJADOS EN {boss.get('pt', 0):.1f}s! ¡SAL DE LAS LÍNEAS!"
                        if locked
                        else f"¡CARGANDO {rtxt} ({boss.get('pt', 0):.1f}s)! Nomos quieto — ¡ATACA!"
                    )
                    self.boss_ray_label.draw()
                elif nphase == "firing":
                    for ex, ey in rays:
                        draw_wide_beam_quad(bx, by, ex, ey, hw + 10.0, (255, 110, 28, 125))
                        draw_wide_beam_quad(bx, by, ex, ey, hw, (255, 210, 65, 225))
                        draw_wide_beam_quad(bx, by, ex, ey, hw * 0.52, (255, 255, 240, 250))
                    arcade.draw_circle_filled(bx, by, hw + 12.0, (255, 245, 200, 235))

                if boss["hp"] > 0:
                    shl = boss.get("shl", 0)
                    arcade.draw_ellipse_filled(bx, by - 46, 86, 24, (16, 12, 8, 150))
                    self._draw_char_texture("assets/sprites/boss", bx, by, 116, boss.get("fr", True))
                    if nphase == "evade":
                        arcade.draw_circle_outline(bx, by, 62, b_accent, 2.5)
                    elif shl == 1:
                        arcade.draw_circle_filled(bx, by, 64, (90, 210, 255, 48))
                        arcade.draw_circle_outline(bx, by, 64, (130, 235, 255, 235), 3.5)
                    elif shl >= 2:
                        arcade.draw_circle_filled(bx, by, 68, (255, 205, 95, 62))
                        arcade.draw_circle_outline(bx, by, 68, (255, 245, 185, 250), 4.5)
                        arcade.draw_circle_outline(bx, by, 58, (120, 235, 255, 225), 3.0)
                    else:
                        arcade.draw_circle_outline(bx, by, 60, (110, 255, 150, 210), 2.5)

                btex = get_quasar_bolt_texture()
                for bt in boss.get("bolts", []):
                    arcade.draw_texture_rect(btex, arcade.LBWH(bt["x"] - 15, bt["y"] - 9, 30, 18), angle=bt.get("a", 0))

                if boss["hp"] > 0:
                    bar_w, bar_h = 420, 15
                    left = SCREEN_WIDTH / 2 - bar_w / 2
                    shl = boss.get("shl", 0)
                    arcade.draw_lbwh_rectangle_filled(left - 6, 10, bar_w + 12, bar_h + 26, (16, 12, 22, 215))
                    arcade.draw_lbwh_rectangle_filled(left, 14, bar_w, bar_h, arcade.color.DARK_RED)
                    bar_col = (120, 230, 255) if shl >= 1 else (arcade.color.LIME_GREEN if nphase != "evade" else b_accent)
                    arcade.draw_lbwh_rectangle_filled(left, 14, bar_w * (boss["hp"] / max(1, boss["mhp"])), bar_h, bar_col)
                    for frac in (0.25, 0.50, 0.75):
                        mx = left + bar_w * frac
                        arcade.draw_line(mx, 14, mx, 14 + bar_h, (18, 14, 24, 210), 1.8)
                    arcade.draw_lbwh_rectangle_outline(left, 14, bar_w, bar_h, arcade.color.WHITE, 2)
                    self.boss_title_label.text = boss.get("title", "STAGE 4 — NOMOS, EL CUÁSAR DE LAPLACE")
                    self.boss_title_label.color = b_accent
                    self.boss_title_label.draw()
            elif bkind == "nihil":
                b_accent = tuple(boss.get("col", (196, 108, 255)))
                bhs = boss.get("bhs", [])
                active_n = sum(1 for bh in bhs if bh.get("st") == "active")
                if active_n > 0:
                    arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (22, 6, 36, min(70, 32 + 12 * active_n)))
                for bh in bhs:
                    bh_st = bh.get("st", "absent")
                    if bh_st == "absent":
                        continue
                    bhx, bhy = bh.get("x", SCREEN_WIDTH / 2), bh.get("y", SCREEN_HEIGHT / 2)
                    bp = bh.get("p", 1.0)
                    bang = bh.get("ang", 0.0)
                    if bh_st == "spawning":
                        r = 16.0 + BlackHoleHazard.VISUAL_DISK_RADIUS * bp
                        arcade.draw_circle_filled(bhx, bhy, r * 0.55, (28, 10, 44, int(130 * bp)))
                        arcade.draw_circle_outline(bhx, bhy, r, (196, 108, 255, int(230 * bp)), 2.5)
                    else:
                        sc = 1.0 if bh_st == "active" else max(0.05, bp)
                        dr = BlackHoleHazard.VISUAL_DISK_RADIUS * sc
                        cr = BlackHoleHazard.CORE_KILL_RADIUS * sc
                        arcade.draw_circle_filled(bhx, bhy, dr, (96, 32, 148, int(82 * sc)))
                        arcade.draw_ellipse_outline(bhx, bhy, dr * 2.1, dr * 0.92, (205, 110, 255, int(215 * sc)), 3.0, tilt_angle=math.degrees(bang * 0.4))
                        arcade.draw_circle_filled(bhx, bhy, cr, (6, 2, 12, 255))
                        arcade.draw_circle_outline(bhx, bhy, cr + 1.5, (235, 175, 255, int(240 * sc)), 2.5)

                if boss["hp"] > 0:
                    bx, by = boss["x"], boss["y"]
                    arcade.draw_ellipse_filled(bx, by - 50, 96, 26, (6, 2, 12, 175))
                    arcade.draw_circle_outline(bx, by, 68, (196, 108, 255, 185), 2.5)
                    self._draw_char_texture("assets/sprites/boss", bx, by, 126, boss.get("fr", True))

                vtex = get_void_orb_texture()
                for orb in boss.get("orbs", []):
                    arcade.draw_texture_rect(vtex, arcade.LBWH(orb["x"] - 13, orb["y"] - 13, 26, 26), angle=orb.get("a", 0))

                if boss["hp"] > 0:
                    bar_w, bar_h = 460, 16
                    left = SCREEN_WIDTH / 2 - bar_w / 2
                    arcade.draw_lbwh_rectangle_filled(left - 6, 10, bar_w + 12, bar_h + 26, (16, 10, 24, 220))
                    arcade.draw_lbwh_rectangle_filled(left, 14, bar_w, bar_h, (46, 14, 34))
                    arcade.draw_lbwh_rectangle_filled(left, 14, bar_w * (boss["hp"] / max(1, boss["mhp"])), bar_h, b_accent)
                    for frac in (1.0 / 3.0, 2.0 / 3.0):
                        mx = left + bar_w * frac
                        arcade.draw_line(mx, 14, mx, 14 + bar_h, (18, 12, 26, 215), 1.8)
                    arcade.draw_lbwh_rectangle_outline(left, 14, bar_w, bar_h, arcade.color.WHITE, 2)
                    self.boss_title_label.text = boss.get("title", "STAGE 5 — NIHIL, EL HORIZONTE DE SUCESOS")
                    self.boss_title_label.color = b_accent
                    self.boss_title_label.draw()
            elif bkind == "aporia":
                amode = boss.get("mode", "truth")
                b_accent = tuple(boss.get("col", (255, 118, 214)))
                bx, by = boss["x"], boss["y"]

                if amode == "paradox":
                    arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (42, 10, 48, 42))

                for fl in boss.get("flares", []):
                    p = fl.get("p", 0.5)
                    r = 10.0 + 16.0 * p
                    arcade.draw_circle_filled(fl["x"], fl["y"], r * 0.65, (235, 95, 255, int(90 + 110 * p)))
                    arcade.draw_circle_outline(fl["x"], fl["y"], r, (255, 190, 255, 235), 2.0)

                if amode == "paradox":
                    dtex = get_doubt_orb_texture()
                    for o in boss.get("orbs", []):
                        arcade.draw_line(bx, by, o["x"], o["y"], (255, 118, 214, 145), 2.5)
                    for o in boss.get("orbs", []):
                        arcade.draw_texture_rect(dtex, arcade.LBWH(o["x"] - 21, o["y"] - 21, 42, 42), angle=o.get("a", 0))
                        ratio = max(0.0, o["hp"] / max(1, o["mhp"]))
                        arcade.draw_lbwh_rectangle_filled(o["x"] - 19, o["y"] + 24, 38, 5, arcade.color.DARK_RED)
                        if ratio > 0:
                            arcade.draw_lbwh_rectangle_filled(o["x"] - 19, o["y"] + 24, 38 * ratio, 5, b_accent)

                if boss["hp"] > 0:
                    arcade.draw_ellipse_filled(bx, by - 48, 92, 24, (14, 6, 20, 160))
                    self._draw_char_texture("assets/sprites/boss", bx, by, 120, boss.get("fr", True))
                    if amode == "paradox":
                        r = 72.0
                        pts = [(bx, by + r), (bx + r, by), (bx, by - r), (bx - r, by)]
                        arcade.draw_polygon_filled(pts, (225, 70, 195, 48))
                        arcade.draw_polygon_outline(pts, (255, 170, 245, 245), 3.5)
                    else:
                        arcade.draw_circle_filled(bx, by, 66, (255, 210, 70, 34))
                        arcade.draw_circle_outline(bx, by, 66, (255, 224, 96, 220), 2.8)

                for sh in boss.get("shards", []):
                    stex = get_paradox_shard_texture(sh.get("k", "truth"))
                    arcade.draw_texture_rect(stex, arcade.LBWH(sh["x"] - 14, sh["y"] - 10, 28, 20), angle=sh.get("a", 0))

                if boss["hp"] > 0:
                    bar_w, bar_h = 440, 15
                    left = SCREEN_WIDTH / 2 - bar_w / 2
                    arcade.draw_lbwh_rectangle_filled(left - 6, 10, bar_w + 12, bar_h + 26, (16, 12, 22, 215))
                    arcade.draw_lbwh_rectangle_filled(left, 14, bar_w, bar_h, arcade.color.DARK_RED)
                    bar_col = b_accent if amode == "paradox" else arcade.color.GOLD
                    arcade.draw_lbwh_rectangle_filled(left, 14, bar_w * (boss["hp"] / max(1, boss["mhp"])), bar_h, bar_col)
                    for frac in (1.0 / 3.0, 2.0 / 3.0):
                        mx = left + bar_w * frac
                        arcade.draw_line(mx, 14, mx, 14 + bar_h, (18, 12, 26, 215), 1.8)
                    arcade.draw_lbwh_rectangle_outline(left, 14, bar_w, bar_h, arcade.color.WHITE, 2)
                    self.boss_title_label.text = boss.get("title", "STAGE 6 — APORÍA, LA NEBULOSA DE LA PARADOJA")
                    self.boss_title_label.color = b_accent
                    self.boss_title_label.draw()
            elif bkind == "tabula":
                b_accent = tuple(boss.get("col", (255, 245, 200)))
                bx, by = boss["x"], boss["y"]
                tph = boss.get("ph", 1)

                for z in boss.get("zones", []):
                    zr, zp, zst = z["r"], z["p"], z["st"]
                    if zst == "safe":
                        arcade.draw_circle_filled(z["x"], z["y"], zr, (40, 140, 235, 72))
                        arcade.draw_circle_outline(z["x"], z["y"], zr, (125, 230, 255, 220), 2.5)
                    elif zst == "warn":
                        arcade.draw_circle_filled(z["x"], z["y"], zr * zp, (255, 195, 70, int(45 + 85 * zp)))
                        arcade.draw_circle_outline(z["x"], z["y"], zr, (255, 235, 130, 240), 2.8)
                    else:
                        arcade.draw_circle_filled(z["x"], z["y"], zr, (235, 45, 35, 155))
                        arcade.draw_circle_outline(z["x"], z["y"], zr, (255, 255, 235, 245), 3.0)

                bh = boss.get("bh")
                if bh and bh.get("st") != "absent":
                    bhx, bhy, bp = bh["x"], bh["y"], bh.get("p", 1.0)
                    sc = 1.0 if bh["st"] == "active" else max(0.1, bp)
                    arcade.draw_circle_filled(bhx, bhy, BlackHoleHazard.VISUAL_DISK_RADIUS * sc, (96, 32, 148, 82))
                    arcade.draw_circle_filled(bhx, bhy, BlackHoleHazard.CORE_KILL_RADIUS * sc, (6, 2, 12, 255))
                    arcade.draw_circle_outline(bhx, bhy, BlackHoleHazard.CORE_KILL_RADIUS * sc + 2, (235, 175, 255, 230), 2.5)

                rit = boss.get("rit", {})
                if rit.get("act"):
                    seq = rit.get("seq", [])
                    st_i = rit.get("st", 0)
                    exp_d = seq[st_i] if st_i < len(seq) else None
                    for d, (px, py) in PAD_COORDS.items():
                        c = arcade.color.LIME_GREEN if (d == exp_d and rit.get("ok")) else (120, 235, 255, 200)
                        arcade.draw_circle_filled(px, py, PAD_RADIUS, (24, 58, 76, 95))
                        arcade.draw_circle_outline(px, py, PAD_RADIUS, c, 2.5)
                        draw_arrow_icon(px, py, d, 18.0, c)
                    pl, pb = SCREEN_WIDTH / 2.0 - 130.0, 434.0
                    arcade.draw_lbwh_rectangle_filled(pl, pb, 260, 56, (14, 24, 34, 235))
                    arcade.draw_lbwh_rectangle_outline(pl, pb, 260, 56, arcade.color.CYAN, 2.2)
                    for idx, d in enumerate(seq):
                        cx = SCREEN_WIDTH / 2.0 + (idx - 1) * 60.0
                        col = arcade.color.LIME_GREEN if idx < st_i else (arcade.color.GOLD if idx == st_i else (150, 235, 255, 220))
                        arcade.draw_lbwh_rectangle_outline(cx - 21, pb + 6, 42, 30, col, 2.2 if idx == st_i else 1.4)
                        draw_arrow_icon(cx, pb + 21, d, 10.5, col)

                rst = boss.get("rst", "none")
                hw = TabulaEncounter.RAY_HALF_WIDTH
                if rst == "aiming":
                    col = (255, 65, 35, 105) if boss.get("rl") else (255, 235, 140, 80)
                    for ex, ey in boss.get("rays", []):
                        draw_wide_beam_quad(bx, by, ex, ey, hw, col)
                        arcade.draw_line(bx, by, ex, ey, (255, 255, 235, 220), 2.5)
                elif rst == "firing":
                    for ex, ey in boss.get("rays", []):
                        draw_wide_beam_quad(bx, by, ex, ey, hw + 8.0, (255, 215, 95, 130))
                        draw_wide_beam_quad(bx, by, ex, ey, hw, (255, 248, 215, 235))
                        draw_wide_beam_quad(bx, by, ex, ey, hw * 0.5, (255, 255, 255, 255))

                if boss.get("mir"):
                    dtex = get_doubt_orb_texture()
                    for o in boss.get("dorbs", []):
                        arcade.draw_line(bx, by, o["x"], o["y"], (255, 165, 240, 155), 2.5)
                        arcade.draw_texture_rect(dtex, arcade.LBWH(o["x"] - 21, o["y"] - 21, 42, 42))

                mtex = get_memory_fragment_texture()
                for m in boss.get("mems", []):
                    arcade.draw_texture_rect(mtex, arcade.LBWH(m["x"] - 18, m["y"] - 18, 36, 36))
                    arcade.draw_circle_outline(m["x"], m["y"], 24, (255, 235, 120, 210), 2.0)

                for b in boss.get("bodies", []):
                    if b.get("sh", True):
                        arcade.draw_ellipse_filled(b["x"], b["y"] - 52, 98, 26, (18, 14, 28, 165))
                    self._draw_char_texture("assets/sprites/boss", b["x"], b["y"], 132, b.get("fr", True), alpha=int(b.get("a", 255)))
                    if boss.get("split"):
                        br = max(0.0, min(1.0, b.get("hp", 1) / max(1, b.get("mhp", 1))))
                        arcade.draw_lbwh_rectangle_filled(b["x"] - 40, b["y"] + 74, 80, 7, arcade.color.DARK_RED)
                        arcade.draw_lbwh_rectangle_filled(b["x"] - 40, b["y"] + 74, 80 * br, 7, b_accent)

                if boss["hp"] > 0:
                    if boss.get("mir"):
                        r = 78.0
                        pts = [(bx, by + r), (bx + r, by), (bx, by - r), (bx - r, by)]
                        arcade.draw_polygon_filled(pts, (255, 140, 235, 50))
                        arcade.draw_polygon_outline(pts, (255, 230, 255, 250), 3.5)
                    elif boss.get("mb", 0) <= 0:
                        arcade.draw_circle_filled(bx, by, 76, (255, 255, 255, 52))
                        arcade.draw_circle_outline(bx, by, 76, (255, 255, 240, 245), 4.0)
                    else:
                        arcade.draw_circle_outline(bx, by, 74, arcade.color.LIME_GREEN, 3.5)

                for orb in boss.get("orbs", []):
                    stex = get_singularity_orb_texture(orb.get("k", "white"))
                    arcade.draw_texture_rect(stex, arcade.LBWH(orb["x"] - 14, orb["y"] - 14, 28, 28), angle=orb.get("a", 0))

                if tph == 3 and boss.get("wo", 0) > 0.02:
                    arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (255, 252, 245, int(190 * boss["wo"])))

                if boss["hp"] > 0:
                    bar_w, bar_h = 500, 17
                    left = SCREEN_WIDTH / 2 - bar_w / 2
                    arcade.draw_lbwh_rectangle_filled(left - 6, 10, bar_w + 12, bar_h + 26, (18, 16, 26, 230))
                    arcade.draw_lbwh_rectangle_filled(left, 14, bar_w, bar_h, (48, 22, 34))
                    bcol = arcade.color.GOLD if boss.get("mb", 0) > 0 else b_accent
                    arcade.draw_lbwh_rectangle_filled(left, 14, bar_w * (boss["hp"] / max(1, boss["mhp"])), bar_h, bcol)
                    for frac in (1.0 / 3.0, 2.0 / 3.0):
                        mx = left + bar_w * frac
                        arcade.draw_line(mx, 14, mx, 14 + bar_h, (20, 16, 28, 225), 2.0)
                    arcade.draw_lbwh_rectangle_outline(left, 14, bar_w, bar_h, arcade.color.WHITE, 2)
                    self.boss_title_label.text = boss.get("title", "JEFE FINAL — TABULA")
                    self.boss_title_label.color = b_accent
                    self.boss_title_label.draw()
            else:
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

                    bar_w, bar_h = 420, 15
                    left = SCREEN_WIDTH / 2 - bar_w / 2
                    b_accent = tuple(boss.get("col", (255, 215, 0)))
                    arcade.draw_lbwh_rectangle_filled(left - 6, 10, bar_w + 12, bar_h + 26, (16, 12, 22, 210))
                    arcade.draw_lbwh_rectangle_filled(left, 14, bar_w, bar_h, arcade.color.DARK_RED)
                    arcade.draw_lbwh_rectangle_filled(left, 14, bar_w * (boss["hp"] / max(1, boss["mhp"])), bar_h, arcade.color.DEEP_SKY_BLUE if boss["sh"] else b_accent)
                    arcade.draw_lbwh_rectangle_outline(left, 14, bar_w, bar_h, arcade.color.WHITE, 2)
                    self.boss_title_label.text = boss.get("title", f"STAGE {snap.get('stage', 1)} — {get_stage_boss_info(snap.get('stage', 1))['boss_title'].upper()}")
                    self.boss_title_label.color = b_accent
                    self.boss_title_label.draw()

        portal = snap.get("portal")
        if portal:
            ptex = _get_big_portal_texture()
            arcade.draw_texture_rect(ptex, arcade.LBWH(portal["x"] - 58, portal["y"] - 31, 116, 62))
            arcade.draw_circle_outline(portal["x"], portal["y"], 68, (120, 235, 255, 160), 2)
            self.portal_label.text = (
                f"PORTAL DE ASCENSIÓN — ¡VICTORIA FINAL! ({portal['in']}/{portal['tot']})"
                if portal.get("ns", 1) <= 0
                else f"PUERTA AL NIVEL {portal['ns']} — Todos al portal ({portal['in']}/{portal['tot']})"
            )
            self.portal_label.draw()

        # Telégrafos y enemigos (clásicos, espíritus del laberinto y nuevos arquetipos Fase 10)
        for e in snap.get("enemies", []):
            draw_enemy_telegraph_from_net(e)
        for e in snap.get("enemies", []):
            sz = int(e.get("sz", 50))
            if e.get("sp"):
                stex = get_corrupted_spirit_texture(e["t"])
                if not e.get("fr", True):
                    stex = stex.flip_left_right()
                arcade.draw_texture_rect(stex, arcade.LBWH(e["x"] - 25, e["y"] - 27, 50, 54))
            elif e["t"] in CUSTOM_ENEMY_TYPES:
                ctex = get_custom_enemy_texture(e["t"])
                if not e.get("fr", True):
                    ctex = ctex.flip_left_right()
                arcade.draw_texture_rect(
                    ctex,
                    arcade.LBWH(e["x"] - sz / 2, e["y"] - sz / 2, sz, sz),
                    alpha=int(e.get("al", 255)),
                )
            else:
                self._draw_char_texture(f"assets/sprites/enemies/{e['t']}", e["x"], e["y"], sz, e.get("fr", True))
            ratio = max(0.0, e["hp"] / max(1, e["mhp"]))
            hp_y = e["y"] + sz / 2 + 4
            arcade.draw_lbwh_rectangle_filled(e["x"] - 17, hp_y, 34, 5, arcade.color.DARK_GRAY)
            arcade.draw_lbwh_rectangle_filled(e["x"] - 17, hp_y, 34 * ratio, 5, arcade.color.RED)

        for ep in snap.get("eprojs", []):
            sz = int(ep.get("sz", 28))
            kind = ep.get("k", "mage")
            tex = _get_mage_orb_texture(sz, kind=kind)
            w, h = tex.width, tex.height
            arcade.draw_texture_rect(tex, arcade.LBWH(ep["x"] - w / 2, ep["y"] - h / 2, w, h), angle=ep.get("a", 0))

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
            if p.get("stmp"):
                arcade.draw_circle_filled(p["x"], p["y"], 34, (255, 165, 45, 70))
                arcade.draw_circle_outline(p["x"], p["y"], 36, (255, 225, 110, 240), 3)
            if p.get("par"):
                arcade.draw_circle_filled(p["x"], p["y"], 36, (235, 130, 255, 65))
                arcade.draw_circle_outline(p["x"], p["y"], 36, (255, 240, 255, 245), 3)
            for ox, oy in p.get("orb", []):
                arcade.draw_circle_filled(ox, oy, 9.5, (255, 185, 45, 180))
                arcade.draw_circle_filled(ox, oy, 5.5, (255, 250, 195, 255))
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
        if snap.get("slow", 0) > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (40, 145, 195, 36))
        if self.hud and mirror_players:
            md = _MirrorDungeon(snap)
            self.hud.draw(mirror_players, md, len(snap.get("enemies", [])))
        mb = snap.get("mb")
        if mb and mb.get("hp", 0) > 0:
            bar_w, bar_h = 390, 14
            left = SCREEN_WIDTH / 2 - bar_w / 2
            mcol = tuple(mb.get("col", (255, 185, 72)))
            arcade.draw_lbwh_rectangle_filled(left - 6, 10, bar_w + 12, bar_h + 24, (18, 12, 26, 215))
            arcade.draw_lbwh_rectangle_filled(left, 14, bar_w, bar_h, (58, 18, 32))
            arcade.draw_lbwh_rectangle_filled(left, 14, bar_w * (mb["hp"] / max(1, mb["mhp"])), bar_h, mcol)
            arcade.draw_lbwh_rectangle_outline(left, 14, bar_w, bar_h, arcade.color.WHITE, 1.8)
            self.boss_title_label.text = f"MINI-BOSS — {mb['name']} ({mb['hp']}/{mb['mhp']})"
            self.boss_title_label.color = mcol
            self.boss_title_label.draw()
        self.reward_banner.draw()
        self.stage_welcome.draw()
        self.lore_plaque_overlay.draw()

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
        if self.stage_welcome.is_active:
            self.stage_welcome.dismiss()
            return
        if self.lore_plaque_overlay.is_open:
            self.lore_plaque_overlay.close()
            return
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
        if self.stage_welcome.is_active:
            if key in (arcade.key.E, arcade.key.ENTER, arcade.key.SPACE, arcade.key.ESCAPE):
                self.stage_welcome.dismiss()
                self.keys_pressed.clear()
            return

        if self.lore_plaque_overlay.is_open:
            if key in (arcade.key.E, arcade.key.ESCAPE, arcade.key.SPACE, arcade.key.ENTER):
                self.lore_plaque_overlay.close()
                self.keys_pressed.clear()
            return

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
        elif key == controls.get("special_p1"):
            self._pending_special = True
        elif key == controls.get("relic_p1"):
            self._pending_relic = True
        elif key == controls.get("potion_p1"):
            self._pending_potion = True
        elif key == controls.get("interact_p1"):
            if self._is_near_plaque():
                self.lore_plaque_overlay.open_for_stage(self.snapshot.get("stage", 1) if self.snapshot else 1)
                self.keys_pressed.clear()
            elif self._is_near_shopkeeper():
                self.shop_open = True
                self.keys_pressed.clear()
            else:
                self._pending_interact = True

    def on_key_release(self, key, modifiers):
        self.keys_pressed.discard(key)
