import argparse
import math
import os
import random
import sys

# En ejecutables --onefile sin consola en Windows, stdout/stderr pueden ser None.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

import arcade
from arcade.types import LBWH, LRBT
from src.config import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    SCREEN_TITLE,
    COLOR_FLOOR,
    SPELL_SPEED,
    TILE_SIZE,
    HEAL_RADIUS,
    CONTROLLER_DEADZONE,
    SHOP_UPGRADES,
    TOTAL_CAMPAIGN_STAGES,
)
from src.dungeon import room
from src.dungeon.dungeon import Dungeon, ENCOUNTER_THEMES
from src.dungeon.labyrinth import OblivionLabyrinth, CorruptedSpirit
from src.dungeon.mnemosiel import (
    OblivionRiftPortal,
    MNEMOSIELD_INTRO_PAGES,
    MNEMOSIELD_TURNIN_PAGES,
)
from src.dungeon.traps import CrushingWall, ArrowTrap, BouncingFireball, RotatingFireBar
from src.entities.player import AngelPlayer
from src.entities.spell import Spell, MeleeSlash, LightningBeam
from src.entities.enemy import Enemy, EnemyProjectile
from src.entities.enemies import create_enemy
from src.entities.minibosses import create_miniboss, MINIBOSS_META
from src.entities.relics import RELIC_CATALOG, ALL_RELIC_IDS, RelicPickup, pick_random_relic_id
from src.controls import controls
from src.entities.companion import NatureCompanion
from src.entities.bosses import create_boss_encounter, BossExitPortal
from src.entities.treasure import RewardBanner
from src.graphics.vfx import VFXManager
from src.graphics.hud import GameHUD, StageWelcomeOverlay, LorePlaqueOverlay, MnemosielDialogueOverlay
from src.audio import audio
from src.views.menu_view import MainMenuView
from src.views.lobby_view import LobbyView
from src.views.end_view import EndGameView
from src.views.shop_view import ShopView
from src.views.pause_view import PauseView
from src.views.stage_summary_view import StageSummaryView


class GameView(arcade.View):
    def __init__(
        self,
        team_config: list,
        controllers: list,
        server=None,
        initial_stage: int = 1,
        start_at_boss_door: bool = False,
        test_mode: bool = False,
    ):
        super().__init__()
        self.team_config = team_config
        self.controllers = controllers
        self.server = server
        self.initial_stage = max(1, initial_stage)
        self.start_at_boss_door = start_at_boss_door
        self.test_mode = test_mode
        self._net_inputs: dict[int, dict] = {}
        self._net_events: list[dict] = []
        self._net_broadcast_timer = 0.0

        self.dungeon = None
        self.player_list = None
        self.companion_list = None
        self.player_physics = []
        self.spell_list = None
        self.beam_list: list[LightningBeam] = []
        self.enemy_list = None
        self.enemy_physics = []
        self.enemy_projectile_list = None  # Nueva lista para proyectiles de artilleros

        # Listas de trampas y Jefe
        self.crusher_list = None
        self.arrow_trap_list = None
        self.trap_projectile_list = None
        self.fireball_list = None
        self.firebar_list: list[RotatingFireBar] = []
        self.boss_encounter = None
        self.boss_portal = None
        self.boss_portal_list = None

        self.stage = 1
        self.keys_pressed = set()
        self.mouse_x = SCREEN_WIDTH / 2
        self.mouse_y = SCREEN_HEIGHT / 2
        self.enemies_defeated = 0
        self.chests_opened = 0
        self.total_gold_earned = 0
        self.stage_enemies_defeated = 0
        self.stage_chests_opened = 0
        self.stage_gold_earned = 0
        self.interact_cooldown = 0.0
        self.reward_banner = RewardBanner()
        self.stage_welcome = StageWelcomeOverlay()
        self.lore_plaque_overlay = LorePlaqueOverlay()
        self.mnemosiel_dialogue = MnemosielDialogueOverlay()
        self.mnemosiel_quest_state = "not_started"  # "not_started" | "active" | "unlocked"
        self.memory_orbs_unlocked = False
        self.oblivion_labyrinth = None
        self.saved_stage7_dungeon = None
        self.vfx = VFXManager()
        self.hud = None
        self.room_fade_alpha = 0.0
        self.world_camera = arcade.camera.Camera2D()
        self.ui_camera = arcade.camera.Camera2D()
        self.cam_x = SCREEN_WIDTH / 2.0
        self.cam_y = SCREEN_HEIGHT / 2.0
        self.time_slow_timer = 0.0
        self.eclipse_decoys: list[dict] = []
        self.relic_blasts: list[dict] = []  # Ondas expansivas visuales (Anillo de Ceniza / Grimorio de la Nova)
        self._test_relic_cycle_idx = 0
        self.test_badge_label = arcade.Text(
            "MODO PRUEBA · [H] Vida · [1-7] Stage · [B] Mini-Boss · [R] Reliquia",
            12,
            13,
            arcade.color.SPRING_GREEN,
            8,
            bold=True,
        )
        self.miniboss_bar_title = arcade.Text("", SCREEN_WIDTH / 2, 34, arcade.color.GOLD, 11, anchor_x="center", bold=True)

    def on_show_view(self):
        self.window.background_color = COLOR_FLOOR
        self.keys_pressed.clear()
        if self.dungeon:
            track = "bgm_boss" if self.dungeon.current_room.is_boss_room else "bgm_dungeon"
            audio.play_music(track)

    def setup(self):
        self.stage = self.initial_stage
        self.player_list = arcade.SpriteList()
        self.companion_list = arcade.SpriteList()
        self.enemies_defeated = 0
        self.chests_opened = 0
        self.total_gold_earned = 0
        self.stage_enemies_defeated = 0
        self.stage_chests_opened = 0
        self.stage_gold_earned = 0
        self.interact_cooldown = 0.0
        self.reward_banner = RewardBanner()
        self.stage_welcome = StageWelcomeOverlay()
        self.lore_plaque_overlay = LorePlaqueOverlay()
        self.mnemosiel_dialogue = MnemosielDialogueOverlay()
        self.mnemosiel_quest_state = "not_started"
        self.memory_orbs_unlocked = False
        self.oblivion_labyrinth = None
        self.saved_stage7_dungeon = None
        self.vfx.clear()

        for idx, cfg in enumerate(self.team_config):
            px = SCREEN_WIDTH / 2 + (idx - 1) * 40
            py = SCREEN_HEIGHT / 2
            player = AngelPlayer(player_id=cfg["id"], element=cfg["element"], x=px, y=py)
            player.input_type = cfg["input_type"]
            player.controller = cfg["controller"]
            self.player_list.append(player)

            if player.element == "naturaleza":
                self.companion_list.append(NatureCompanion(owner=player))

        self.dungeon = Dungeon(stage=self.stage, num_players=len(self.player_list))
        if self.start_at_boss_door:
            self.dungeon.current_coords = self.dungeon.boss_parent_coords
            parent_room = self.dungeon.current_room
            parent_room.enemy_spawns = []
            parent_room.unlock_doors()
        self.hud = GameHUD(self.player_list)
        self._load_current_room()
        if self.start_at_boss_door:
            for idx, p in enumerate(self.player_list):
                p.center_x = SCREEN_WIDTH / 2 + (idx - 1) * 36
                p.center_y = SCREEN_HEIGHT - TILE_SIZE * 2.4
        self.stage_welcome.show(self.stage)
        self._emit_net({"t": "welcome", "stage": self.stage})
        self._broadcast_snapshot()

    def advance_to_next_stage(self):
        """Avanza al siguiente nivel aleatorio conservando el equipo, oro y mejoras."""
        self.stage += 1
        self.stage_enemies_defeated = 0
        self.stage_chests_opened = 0
        self.stage_gold_earned = 0
        self.boss_portal = None
        self.boss_portal_list = arcade.SpriteList()
        self.reward_banner = RewardBanner()
        self.mnemosiel_dialogue.close_immediate()
        self.mnemosiel_quest_state = "not_started"
        self.memory_orbs_unlocked = False
        self.oblivion_labyrinth = None
        self.saved_stage7_dungeon = None
        self.vfx.clear()

        for idx, player in enumerate(self.player_list):
            player.reset_stage_potion_limit()
            if not player.is_alive:
                player.hp = max(1, int(player.max_hp * 0.35))
                player.alpha = 255
            else:
                player.heal(max(15, int(player.max_hp * 0.35)))
            player.center_x = SCREEN_WIDTH / 2 + (idx - 1) * 40
            player.center_y = SCREEN_HEIGHT / 2
            player.invuln_timer = 0.8

        self.dungeon = Dungeon(stage=self.stage, num_players=len(self.player_list))
        self._load_current_room()
        self.stage_welcome.show(self.stage)
        self._emit_net({"t": "welcome", "stage": self.stage})
        self._broadcast_snapshot()

    def _emit_net(self, event: dict):
        if self.server is not None:
            self._net_events.append(event)

    def _poll_network(self):
        if self.server is None:
            return
        for pid, msg in self.server.poll():
            mtype = msg.get("type")
            if mtype == "input":
                prev = self._net_inputs.get(pid, {})
                self._net_inputs[pid] = {
                    "dx": float(msg.get("dx", 0.0)),
                    "dy": float(msg.get("dy", 0.0)),
                    "ax": float(msg.get("ax", SCREEN_WIDTH / 2)),
                    "ay": float(msg.get("ay", SCREEN_HEIGHT / 2)),
                    "sh": bool(prev.get("sh") or msg.get("sh")),
                    "sp": bool(prev.get("sp") or msg.get("sp")),
                    "it": bool(prev.get("it") or msg.get("it")),
                    "pt": bool(prev.get("pt") or msg.get("pt")),
                    "rl": bool(prev.get("rl") or msg.get("rl")),
                }
            elif mtype == "shop_buy":
                up_id = msg.get("upgrade_id")
                up_cfg = next((u for u in SHOP_UPGRADES if u["id"] == up_id), None)
                player = next((p for p in self.player_list if p.player_id == pid), None)
                if player and up_cfg:
                    ok, fb = player.buy_upgrade(up_cfg, all_players=self.player_list)
                    if ok:
                        audio.play_sfx("shop_buy")
                    self.server.send_to(pid, {"type": "shop_feedback", "ok": ok, "msg": fb})
                    self._broadcast_snapshot()

    def _broadcast_snapshot(self, view_mode: str = "game", meta: dict | None = None):
        if self.server is None or self.dungeon is None:
            return
        room = self.dungeon.current_room

        boss_data = self.boss_encounter.to_net_dict() if self.boss_encounter else None

        portal_data = None
        if self.boss_portal:
            ins, tot = self.boss_portal.count_players_inside(self.player_list)
            portal_data = {
                "x": round(self.boss_portal.center_x, 1),
                "y": round(self.boss_portal.center_y, 1),
                "ns": self.boss_portal.next_stage,
                "in": ins,
                "tot": tot,
            }

        payload = {
            "type": "snapshot",
            "view": view_mode,
            "meta": meta or {},
            "stage": self.stage,
            "rc": list(room.coords),
            "rm": {
                "doors": sorted(list(room.doors)),
                "pillars": [list(p) for p in room.pillars],
                "cl": room.cleared,
                "boss": room.is_boss_room,
                "bdir": room.boss_door_dir,
                "lab": room.is_labyrinth_room,
                "cols": room.grid_cols,
                "rows": room.grid_rows,
                "rt": room.room_type,
            },
            "lab": getattr(self.dungeon, "is_labyrinth", False),
            "souls": [
                self.oblivion_labyrinth.souls_collected if self.oblivion_labyrinth else 0,
                OblivionLabyrinth.TOTAL_SOULS,
            ],
            "map": [
                {
                    "c": list(c),
                    "v": r.visited,
                    "cl": r.cleared,
                    "b": r.is_boss_room,
                    "t": bool(r.trap_configs),
                    "s": r.shopkeeper is not None,
                    "ch": (r.chest.state if r.chest else None),
                    "rt": getattr(r, "room_type", "normal"),
                }
                for c, r in self.dungeon.rooms.items()
            ],
            "chest": (
                {"x": round(room.chest.center_x, 1), "y": round(room.chest.center_y, 1), "r": room.chest.rarity, "st": room.chest.state}
                if room.chest else None
            ),
            "shop": (
                [round(room.shopkeeper.center_x, 1), round(room.shopkeeper.center_y, 1)]
                if room.shopkeeper else None
            ),
            "plaque": (
                [round(room.lore_plaque.center_x, 1), round(room.lore_plaque.center_y, 1)]
                if room.lore_plaque else None
            ),
            "mnemo": (
                [round(room.mnemosiel.center_x, 1), round(room.mnemosiel.center_y, 1), room.mnemosiel.unlocked]
                if room.mnemosiel else None
            ),
            "rift": (
                [round(room.oblivion_rift.center_x, 1), round(room.oblivion_rift.center_y, 1), room.oblivion_rift.is_return]
                if room.oblivion_rift else None
            ),
            "soul": (
                [round(room.soul_fragment.center_x, 1), round(room.soul_fragment.center_y, 1), room.soul_fragment.locked]
                if (room.soul_fragment and not room.soul_fragment.collected) else None
            ),
            "relics": [
                {"x": round(rp.center_x, 1), "y": round(rp.center_y, 1), "id": rp.relic_id}
                for rp in room.relic_pickups
            ],
            "slow": round(self.time_slow_timer, 2),
            "decoys": [
                {"x": round(dc["x"], 1), "y": round(dc["y"], 1), "r": round(dc["t"] / 0.6, 2)}
                for dc in self.eclipse_decoys
            ],
            "rblasts": [
                {"x": round(b["x"], 1), "y": round(b["y"], 1), "r": b["r"], "p": round(1.0 - b["t"] / b["dur"], 2), "c": list(b["c"])}
                for b in self.relic_blasts
            ],
            "players": [
                {
                    "id": p.player_id,
                    "el": p.element,
                    "x": round(p.center_x, 1),
                    "y": round(p.center_y, 1),
                    "hp": p.hp,
                    "mhp": p.max_hp,
                    "g": p.gold,
                    "pot": p.potions,
                    "pb": p.potions_bought_this_stage,
                    "st": round(p.special_timer, 2),
                    "scd": round(p.special_cooldown_duration, 2),
                    "fr": p.facing_right,
                    "sh": p.is_shield_blocking,
                    "col": list(p.spell_color[:3]),
                    "dmg": p.damage,
                    "spd": p.move_speed,
                    "ulvl": dict(p.upgrade_levels),
                    "ar": p.active_relic_id,
                    "at": round(p.active_relic_timer, 2),
                    "acd": round(p.active_relic_cooldown, 2),
                    "pr": list(p.passive_relics),
                    "par": p.parry_timer > 0,
                    "stmp": p.stampede_timer > 0,
                    "orb": [[round(ox, 1), round(oy, 1)] for ox, oy in p.get_orbit_orb_positions()],
                }
                for p in self.player_list
            ],
            "comps": [
                {"x": round(c.center_x, 1), "y": round(c.center_y, 1), "fr": c.facing_right}
                for c in self.companion_list
            ],
            "enemies": [
                {
                    "t": e.enemy_type,
                    "x": round(e.center_x, 1),
                    "y": round(e.center_y, 1),
                    "hp": e.hp,
                    "mhp": e.max_hp,
                    "fr": e.facing_right,
                    "sp": getattr(e, "is_corrupted_spirit", False),
                    "sz": getattr(e, "display_size", 50),
                    "al": int(getattr(e, "alpha", 255)),
                    "tel": e.to_net_extra(),
                }
                for e in self.enemy_list
            ],
            "eprojs": [
                {
                    "x": round(ep.center_x, 1),
                    "y": round(ep.center_y, 1),
                    "sz": ep.orb_size,
                    "a": round(ep.angle, 1),
                    "k": getattr(ep, "kind", "mage"),
                }
                for ep in self.enemy_projectile_list
            ],
            "spells": [
                {
                    "x": round(sp.center_x, 1),
                    "y": round(sp.center_y, 1),
                    "c": list(sp.spell_color[:3]),
                    "m": sp.is_melee,
                    "a": round(sp.angle, 1),
                    "sz": 14,
                }
                for sp in self.spell_list
            ],
            "beams": [
                {"x1": round(b.start_x, 1), "y1": round(b.start_y, 1), "x2": round(b.end_x, 1), "y2": round(b.end_y, 1)}
                for b in self.beam_list
            ],
            "crushers": [
                {"x": round(c.center_x, 1), "y": round(c.center_y, 1), "w": c.width}
                for c in self.crusher_list
            ],
            "aboxes": [
                {"x": round(a.center_x, 1), "y": round(a.center_y, 1)}
                for a in self.arrow_trap_list
            ],
            "arrows": [
                {"x": round(a.center_x, 1), "y": round(a.center_y, 1), "a": round(a.angle, 1)}
                for a in self.trap_projectile_list
            ],
            "fballs": [
                {"x": round(f.center_x, 1), "y": round(f.center_y, 1), "sz": f.width, "a": round(f.angle, 1)}
                for f in self.fireball_list
            ],
            "fbars": [fb.to_net_dict() for fb in self.firebar_list],
            "boss": boss_data,
            "mb": (
                {
                    "name": mb.miniboss_name,
                    "sub": mb.miniboss_subtitle,
                    "hp": mb.hp,
                    "mhp": mb.max_hp,
                    "col": list(mb.miniboss_color),
                }
                if (mb := next((e for e in self.enemy_list if getattr(e, "is_miniboss", False)), None)) is not None
                else None
            ),
            "portal": portal_data,
            "ev": self._net_events,
        }
        self._net_events = []
        self.server.broadcast(payload)

    def _load_current_room(self, entered_from: str = None):
        room = self.dungeon.current_room
        first_visit = not room.visited
        room.visited = True
        self.room_fade_alpha = 210.0 if entered_from else 120.0
        self.spell_list = arcade.SpriteList()
        self.beam_list = []
        self.enemy_list = arcade.SpriteList()
        self.enemy_physics = []
        self.enemy_projectile_list = arcade.SpriteList()
        self.player_physics = []

        self.crusher_list = arcade.SpriteList()
        self.arrow_trap_list = arcade.SpriteList()
        self.trap_projectile_list = arcade.SpriteList()
        self.fireball_list = arcade.SpriteList()
        self.firebar_list = []
        self.boss_portal_list = arcade.SpriteList()
        self.boss_portal = None
        self.time_slow_timer = 0.0
        self.eclipse_decoys = []
        self.relic_blasts = []
        self.vfx.clear()

        scaling = self.dungeon.scaling
        if room.is_boss_room:
            if not room.cleared:
                self.boss_encounter = create_boss_encounter(
                    stage=self.stage,
                    num_players=len(self.player_list),
                    memory_orbs_unlocked=self.memory_orbs_unlocked,
                )
                # Si entras contra Tabula SIN haber desbloqueado los Orbes de Memoria, dejar abierta la puerta SUR para retirarte!
                if self.stage >= TOTAL_CAMPAIGN_STAGES and not self.memory_orbs_unlocked:
                    for d in list(room.door_triggers):
                        if d.direction == "S":
                            d.update_state(True)
                            if d in room.wall_list:
                                room.wall_list.remove(d)
                            if d in room.locked_doors:
                                room.locked_doors.remove(d)
            else:
                self.boss_encounter = None
                next_st = 0 if self.stage >= TOTAL_CAMPAIGN_STAGES else self.stage + 1
                self.boss_portal = BossExitPortal(next_stage=next_st)
                self.boss_portal_list.append(self.boss_portal)
        else:
            self.boss_encounter = None
        audio.play_music("bgm_boss" if (room.is_boss_room and not room.cleared) else "bgm_dungeon")

        # Encontrar la puerta por la que entramos (opuesta a la dirección de movimiento)
        opposite = {"N": "S", "S": "N", "E": "W", "W": "E"}
        entry_door = None
        if entered_from:
            entry_dir = opposite[entered_from]
            for d in room.door_triggers:
                if d.direction == entry_dir:
                    entry_door = d
                    break

        for idx, player in enumerate(self.player_list):
            offset = (idx - 1) * 24
            if entry_door:
                if entered_from == "N":
                    player.center_x = entry_door.center_x + offset
                    player.center_y = entry_door.center_y + TILE_SIZE * 1.2
                elif entered_from == "S":
                    player.center_x = entry_door.center_x + offset
                    player.center_y = entry_door.center_y - TILE_SIZE * 1.2
                elif entered_from == "E":
                    player.center_x = entry_door.center_x + TILE_SIZE * 1.2
                    player.center_y = entry_door.center_y + offset
                elif entered_from == "W":
                    player.center_x = entry_door.center_x - TILE_SIZE * 1.2
                    player.center_y = entry_door.center_y + offset

            if entered_from and player.is_alive:
                # Breve protección de spawn al cruzar puerta
                player.invuln_timer = max(player.invuln_timer, 0.6)
            self.player_physics.append((player, arcade.PhysicsEngineSimple(player, room.wall_list)))

        for comp in self.companion_list:
            comp.center_x = comp.owner.center_x - 28
            comp.center_y = comp.owner.center_y - 28

        # Cargar enemigos respetando la composición temática de la sala (pura o combinada)
        if not room.cleared and not room.is_boss_room:
            archetypes = ["melee", "flanker", "ranged"]
            room_types = getattr(room, "enemy_types", None) or []
            for idx, (sx, sy) in enumerate(room.enemy_spawns):
                if idx < len(room_types):
                    e_type = room_types[idx]
                else:
                    e_type = archetypes[idx % len(archetypes)] if len(room.enemy_spawns) >= 3 else random.choice(archetypes)
                common_kw = dict(
                    enemy_type=e_type,
                    hp_scale=scaling["enemy_hp_scale"],
                    damage_scale=scaling["enemy_damage_scale"],
                    speed_scale=scaling["enemy_speed_scale"],
                    proj_speed_scale=scaling["projectile_speed_scale"],
                    proj_damage=scaling["mage_proj_damage"],
                    proj_size=scaling["mage_proj_size"],
                )
                if room.is_labyrinth_room:
                    enemy = CorruptedSpirit(sx, sy, **common_kw)
                else:
                    enemy = create_enemy(sx, sy, stage=self.stage, **common_kw)
                self.enemy_list.append(enemy)
                self.enemy_physics.append((enemy, arcade.PhysicsEngineSimple(enemy, room.wall_list)))

            # Si es Salón de Mini-Boss, invocar al Mini-Boss único en el centro del salón!
            if room.room_type == "miniboss" and getattr(room, "miniboss_id", None):
                mb_x = room.pixel_width / 2.0
                mb_y = room.pixel_height / 2.0 + 48.0
                mb = create_miniboss(
                    mb_x,
                    mb_y,
                    room.miniboss_id,
                    stage=self.stage,
                    num_players=len(self.player_list),
                    hp_scale=scaling["enemy_hp_scale"],
                    damage_scale=scaling["enemy_damage_scale"],
                    speed_scale=scaling["enemy_speed_scale"],
                    proj_speed_scale=scaling["projectile_speed_scale"],
                    proj_damage=scaling["mage_proj_damage"],
                    proj_size=scaling["mage_proj_size"],
                )
                self.enemy_list.append(mb)
                self.enemy_physics.append((mb, arcade.PhysicsEngineSimple(mb, room.wall_list)))

        # Cargar trampas de la sala
        for cfg in room.trap_configs:
            t_type = cfg["type"]
            if t_type == "crusher":
                self.crusher_list.append(
                    CrushingWall(cfg["x"], cfg["start_y"], cfg["width"], cfg["min_y"], cfg.get("speed", 0.85))
                )
            elif t_type == "arrow_box":
                self.arrow_trap_list.append(
                    ArrowTrap(
                        cfg["x"],
                        cfg["y"],
                        cfg["dx"],
                        cfg["dy"],
                        cfg.get("interval", 1.5),
                        speed=cfg.get("speed", 6.5),
                        damage=cfg.get("damage", 20),
                    )
                )
            elif t_type == "fireball":
                self.fireball_list.append(
                    BouncingFireball(
                        cfg["x"],
                        cfg["y"],
                        cfg["vx"],
                        cfg["vy"],
                        cfg.get("size", 22),
                        damage=cfg.get("damage", 20),
                    )
                )
            elif t_type == "firebar":
                self.firebar_list.append(
                    RotatingFireBar(
                        cfg["x"],
                        cfg["y"],
                        orb_count=cfg.get("orb_count", 6),
                        spacing=cfg.get("spacing", 24.0),
                        angular_speed=cfg.get("angular_speed", 1.5),
                        start_angle=cfg.get("start_angle", 0.0),
                        arms=cfg.get("arms", 1),
                        damage=cfg.get("damage", 20),
                    )
                )

        # Ajustar cámara inmediatamente a la nueva sala (soporta salas estándar y salones grandes/largos)
        self._snap_camera(room)

        if first_visit and entered_from:
            if room.room_type == "treasure":
                self.reward_banner.show("¡CÁMARA DEL TESORO OCULTA! Has superado las trampas — reclama el Cofre Épico", duration=3.6, color=arcade.color.GOLD)
            elif room.room_type == "miniboss":
                mb_meta = MINIBOSS_META.get(getattr(room, "miniboss_id", "") or "", None)
                if mb_meta:
                    self.reward_banner.show(
                        f"¡MINI-BOSS: {mb_meta['name']}! — {mb_meta['subtitle']}",
                        duration=3.8,
                        color=mb_meta["color"],
                    )
                else:
                    self.reward_banner.show("¡SALÓN DE MINI-BOSS! Derrota a la guardia para desbloquear el Cofre Épico", duration=3.4, color=(255, 165, 235))
            elif room.room_type == "normal" and not room.cleared and room.encounter_theme in ENCOUNTER_THEMES:
                tinfo = ENCOUNTER_THEMES[room.encounter_theme]
                prefix = "Gran Salón · " if (room.grid_cols > 20 or room.grid_rows > 11) else ""
                self.reward_banner.show(f"{prefix}{tinfo['label']}", duration=2.4, color=tinfo["color"])
            elif room.grid_cols > 20 or room.grid_rows > 11:
                self.reward_banner.show("Gran Salón del Calabozo — ¡la cámara sigue tus pasos!", duration=2.2, color=arcade.color.CYAN)

    def _compute_camera_target(self, room) -> tuple[float, float]:
        """Calcula el centro objetivo de la cámara acotado a los límites reales de la sala."""
        half_w = SCREEN_WIDTH / 2.0
        half_h = SCREEN_HEIGHT / 2.0
        max_cx = max(half_w, room.pixel_width - half_w)
        max_cy = max(half_h, room.pixel_height - half_h)

        if max_cx <= half_w + 1.0 and max_cy <= half_h + 1.0:
            return half_w, half_h

        # Seguir a los jugadores locales vivos (o a P1 en modo Host online)
        local_alive = [p for p in self.player_list if p.is_alive and p.input_type != "net"]
        focus = local_alive or [p for p in self.player_list if p.is_alive]
        if not focus:
            return half_w, half_h

        fx = sum(p.center_x for p in focus) / len(focus)
        fy = sum(p.center_y for p in focus) / len(focus)
        return max(half_w, min(max_cx, fx)), max(half_h, min(max_cy, fy))

    def _snap_camera(self, room):
        self.cam_x, self.cam_y = self._compute_camera_target(room)

    def _screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        return self.cam_x - SCREEN_WIDTH / 2.0 + sx, self.cam_y - SCREEN_HEIGHT / 2.0 + sy

    def _shoot_spell(self, player: AngelPlayer, target_x: float, target_y: float):
        if not player.can_shoot():
            return
        player.facing_right = target_x >= player.center_x
        player.trigger_attack_animation(0.18)
        dmg = player.damage
        is_crit = False
        speed_mult = 1.0
        if player.has_passive("lente_cuasar"):
            speed_mult = 1.35
            if random.random() < 0.25:
                dmg = int(round(dmg * 1.75))
                is_crit = True
        if player.element == "caballero":
            attack = MeleeSlash(player, target_x, target_y, dmg)
            audio.play_sfx("melee", volume=0.45)
        else:
            attack = Spell(
                player.center_x, player.center_y,
                target_x, target_y,
                SPELL_SPEED * speed_mult, player.spell_color, dmg, player.element
            )
            audio.play_sfx("spell", volume=0.38)
        attack.is_crit = is_crit
        self.spell_list.append(attack)

        # Reliquia Pasiva única de Solipsia: cada 3 ataques dispara 2 ecos prismáticos extra
        if player.has_passive("nucleo_solipsia"):
            player.solipsia_shot_counter += 1
            if player.solipsia_shot_counter >= 3:
                player.solipsia_shot_counter = 0
                base_ang = math.atan2(target_y - player.center_y, target_x - player.center_x)
                echo_dmg = max(12, int(round(player.damage * 0.85)))
                nearby = sorted(
                    list(self.enemy_list),
                    key=lambda e: math.hypot(e.center_x - player.center_x, e.center_y - player.center_y),
                )
                for i, off in enumerate((-0.34, 0.34)):
                    if i < len(nearby):
                        tx, ty = nearby[i].center_x, nearby[i].center_y
                    else:
                        a = base_ang + off
                        tx = player.center_x + math.cos(a) * 200
                        ty = player.center_y + math.sin(a) * 200
                    echo_sp = Spell(
                        player.center_x, player.center_y, tx, ty,
                        SPELL_SPEED * 1.25, (255, 224, 96), echo_dmg, player.element, size=14
                    )
                    self.spell_list.append(echo_sp)

        player.reset_cooldown()

    def _use_active_relic(self, player: AngelPlayer, target_x: float, target_y: float):
        """Activa la Reliquia Activa equipada por el jugador (tecla F por defecto, configurable en Controles)."""
        if not player.can_use_active_relic():
            return
        rid = player.active_relic_id
        room = self.dungeon.current_room
        dx = target_x - player.center_x
        dy = target_y - player.center_y
        dist = math.hypot(dx, dy)
        if dist < 1e-3:
            dir_x, dir_y = player.aim_dx, player.aim_dy
        else:
            dir_x, dir_y = dx / dist, dy / dist
        player.facing_right = dir_x >= 0

        if rid == "sombrero_estampida":
            # Dash de embestida imparable que arrolla y empuja enemigos
            player.stampede_timer = 0.24
            player.stampede_vx = dir_x * 14.5
            player.stampede_vy = dir_y * 14.5
            player.stampede_hit_ids.clear()
            audio.play_sfx("special", volume=0.65)
            self.vfx.ring_burst(player.center_x, player.center_y, (255, 185, 72), count=16, speed=175, size=11)
            self.vfx.spawn_text("¡ESTAMPIDA!", player.center_x, player.top + 14, (255, 205, 85), 12, lifetime=0.8)
            self.vfx.add_shake(4.5, 0.16)

        elif rid == "reloj_arena_aion":
            # Ralentización temporal de enemigos y proyectiles durante 3.5s
            self.time_slow_timer = 3.5
            audio.play_sfx("special", volume=0.65)
            self.vfx.ring_burst(player.center_x, player.center_y, (96, 236, 245), count=22, speed=210, size=12)
            self.vfx.spawn_text("¡TIEMPO RALENTIZADO!", player.center_x, player.top + 16, (96, 236, 245), 12, lifetime=1.1)

        elif rid == "espejo_aporia":
            # Escudo Espejo prismático (2.8s): bloquea golpes y refleja proyectiles enemigos al x2.5
            player.parry_timer = 2.8
            audio.play_sfx("special", volume=0.62)
            self.vfx.ring_burst(player.center_x, player.center_y, (235, 138, 255), count=22, speed=180, size=12)
            self.vfx.spawn_text("¡ESPEJO ACTIVO (2.8s)!", player.center_x, player.top + 14, (245, 175, 255), 12, lifetime=1.1)

        elif rid == "capa_eclipse":
            # Teletransporte sombrío hasta 180px respetando muros + clon explosivo en el origen
            old_x, old_y = player.center_x, player.center_y
            dest_x, dest_y = old_x, old_y
            for step in range(18, 185, 14):
                nx = old_x + dir_x * step
                ny = old_y + dir_y * step
                if nx < TILE_SIZE * 1.3 or nx > room.pixel_width - TILE_SIZE * 1.3:
                    break
                if ny < TILE_SIZE * 1.3 or ny > room.pixel_height - TILE_SIZE * 1.3:
                    break
                if room._to_cell(nx, ny) in room.blocked_cells:
                    break
                dest_x, dest_y = nx, ny
            player.center_x, player.center_y = dest_x, dest_y
            self.eclipse_decoys.append({
                "x": old_x,
                "y": old_y,
                "t": 0.60,
                "dmg": max(34, int(round(player.damage * 2.4))),
                "owner": player,
            })
            audio.play_sfx("special", volume=0.6)
            self.vfx.burst(old_x, old_y, (130, 95, 225), count=12, speed=130, size=10)
            self.vfx.ring_burst(dest_x, dest_y, (236, 194, 82), count=14, speed=155, size=10)
            self.vfx.spawn_text("¡PASO ECLIPSE!", dest_x, player.top + 14, (236, 194, 82), 11, lifetime=0.8)

        elif rid == "grimoire_nova":
            # GRAN EXPLOSIÓN ESTELAR inmediata (230px, x3.2 daño) + 12 llamas ardientes (x2.4 daño)
            blast_radius = 230.0
            blast_dmg = max(62, int(round(player.damage * 3.2)))
            orb_dmg = max(38, int(round(player.damage * 2.4)))
            self.relic_blasts.append({
                "x": player.center_x,
                "y": player.center_y,
                "r": blast_radius,
                "t": 0.48,
                "dur": 0.48,
                "c": (255, 118, 38),
            })
            audio.play_sfx("explosion", volume=0.72)
            self.vfx.ring_burst(player.center_x, player.center_y, (255, 145, 45), count=28, speed=245, size=15)
            self.vfx.burst(player.center_x, player.center_y, (255, 235, 120), count=20, speed=195, size=12)
            self.vfx.spawn_text("¡SUPERNOVA!", player.center_x, player.top + 18, arcade.color.GOLD, 14, lifetime=1.0)
            self.vfx.add_shake(8.5, 0.30)

            for enemy in list(self.enemy_list):
                if math.hypot(enemy.center_x - player.center_x, enemy.center_y - player.center_y) <= blast_radius:
                    enemy.apply_knockback(player.center_x, player.center_y, 70, room.wall_list)
                    died = enemy.apply_element_hit("fuego", blast_dmg)
                    self.vfx.spawn_text(f"-{enemy.last_damage_taken}", enemy.center_x, enemy.top + 10, arcade.color.GOLD, 13)
                    if died:
                        self._handle_enemy_death(enemy, room)

            if self.boss_encounter:
                for target in list(self.boss_encounter.boss_list):
                    if math.hypot(target.center_x - player.center_x, target.center_y - player.center_y) <= blast_radius + 45.0:
                        _, dealt, blocked = self.boss_encounter.try_damage_boss("fuego", blast_dmg, hit_sprite=target, vfx=self.vfx)
                        if not blocked and dealt > 0:
                            self.vfx.spawn_text(f"-{dealt}", target.center_x, target.center_y + 18, arcade.color.GOLD, 14)

            for i in range(12):
                ang = i * (math.tau / 12.0)
                tx = player.center_x + math.cos(ang) * 180
                ty = player.center_y + math.sin(ang) * 180
                sp = Spell(player.center_x, player.center_y, tx, ty, SPELL_SPEED * 1.1, (255, 135, 42), orb_dmg, "fuego", size=24)
                self.spell_list.append(sp)

        player.reset_active_relic_cooldown()

    def _use_special_ability(self, player: AngelPlayer, target_x: float, target_y: float):
        if not player.can_use_special():
            return
        player.facing_right = target_x >= player.center_x
        player.trigger_attack_animation(0.28)

        el = player.element
        room = self.dungeon.current_room
        if el == "naturaleza":
            audio.play_sfx("heal", volume=0.55)
            self.vfx.ring_burst(player.center_x, player.center_y, arcade.color.SPRING_GREEN, count=18, speed=175)
            for ally in self.player_list:
                if math.hypot(ally.center_x - player.center_x, ally.center_y - player.center_y) <= HEAL_RADIUS:
                    was_dead = not ally.is_alive
                    ally.heal(35)
                    self.vfx.spawn_text(
                        "¡REVIVIDO!" if was_dead else "+35 HP",
                        ally.center_x, ally.top + 10, arcade.color.SPRING_GREEN, 12
                    )
        elif el == "fuego":
            audio.play_sfx("special", volume=0.5)
            big_spell = Spell(
                player.center_x, player.center_y, target_x, target_y,
                SPELL_SPEED * 0.85, arcade.color.GOLD, player.damage * 2, el, size=26
            )
            self.spell_list.append(big_spell)
            self.vfx.burst(player.center_x, player.center_y, arcade.color.ORANGE_RED, count=10, speed=120)
        elif el == "oscuridad":
            audio.play_sfx("special", volume=0.5)
            base_angle = math.atan2(target_y - player.center_y, target_x - player.center_x)
            for offset in (-0.25, 0, 0.25):
                tx = player.center_x + math.cos(base_angle + offset) * 100
                ty = player.center_y + math.sin(base_angle + offset) * 100
                bolt = Spell(
                    player.center_x, player.center_y, tx, ty,
                    SPELL_SPEED * 1.3, arcade.color.MAGENTA, player.damage, el, size=12
                )
                self.spell_list.append(bolt)
            self.vfx.burst(player.center_x, player.center_y, arcade.color.BLUE_VIOLET, count=10, speed=130)
        elif el == "rayo":
            # Rayo direccional perforante de alto poder que atraviesa múltiples enemigos
            beam_damage = max(30, int(round(player.damage * 2.4)))
            beam = LightningBeam(
                player.center_x,
                player.center_y,
                target_x,
                target_y,
                room=room,
                damage=beam_damage,
            )
            self.beam_list.append(beam)
            audio.play_sfx("boss_ray", volume=0.55)
            self.vfx.add_shake(6.0, 0.22)
            self.vfx.burst(player.center_x, player.center_y, arcade.color.YELLOW, count=10, speed=150)

            for enemy in list(self.enemy_list):
                if beam.hits_point(enemy.center_x, enemy.center_y, extra_radius=22.0):
                    died = enemy.apply_element_hit("rayo", beam_damage)
                    enemy.apply_knockback(player.center_x, player.center_y, 26, room.wall_list)
                    if enemy.last_reaction_triggered:
                        audio.play_sfx("reaction", volume=0.6)
                        self.vfx.ring_burst(enemy.center_x, enemy.center_y, arcade.color.GOLD, count=14, speed=180)
                        self.vfx.spawn_text(
                            f"-{enemy.last_damage_taken} {enemy.last_reaction_triggered}",
                            enemy.center_x, enemy.top + 10, arcade.color.GOLD, 13
                        )
                    else:
                        self.vfx.burst(enemy.center_x, enemy.center_y, arcade.color.YELLOW, count=10, speed=145)
                        self.vfx.spawn_text(f"-{enemy.last_damage_taken}", enemy.center_x, enemy.top + 8, arcade.color.YELLOW, 13)
                    if died:
                        audio.play_sfx("enemy_death", volume=0.45)
                        self.vfx.burst(enemy.center_x, enemy.center_y, arcade.color.CRIMSON, count=14, speed=165)
                        self._handle_enemy_death(enemy, room)

            if self.boss_encounter:
                for target in list(self.boss_encounter.boss_list):
                    if beam.hits_point(target.center_x, target.center_y, extra_radius=46.0):
                        _, dealt, blocked = self.boss_encounter.try_damage_boss(
                            "rayo", beam_damage, hit_sprite=target, vfx=self.vfx
                        )
                        if blocked:
                            block_txt = getattr(self.boss_encounter, "last_block_label", "¡INMUNE!")
                            self.vfx.burst(target.center_x, target.center_y, arcade.color.CYAN, count=8, speed=110)
                            self.vfx.spawn_text(block_txt, target.center_x, target.center_y + 18, arcade.color.GOLD if block_txt != "¡INMUNE!" else arcade.color.CYAN, 12)
                        elif getattr(target, "last_reaction_triggered", ""):
                            audio.play_sfx("reaction", volume=0.6)
                            self.vfx.ring_burst(target.center_x, target.center_y, arcade.color.GOLD, count=16, speed=190)
                            self.vfx.spawn_text(f"-{dealt} {target.last_reaction_triggered}", target.center_x, target.center_y + 18, arcade.color.GOLD, 14)
                        else:
                            self.vfx.burst(target.center_x, target.center_y, arcade.color.YELLOW, count=12, speed=160)
                            self.vfx.spawn_text(f"-{dealt}", target.center_x, target.center_y + 14, arcade.color.YELLOW, 14)

                for t in list(self.boss_encounter.tentacle_list):
                    if beam.hits_point(t.center_x, t.center_y, extra_radius=24.0):
                        died = t.apply_element_hit("rayo", beam_damage)
                        self.vfx.burst(t.center_x, t.center_y, arcade.color.YELLOW, count=10, speed=140)
                        self.vfx.spawn_text(f"-{beam_damage}", t.center_x, t.top + 8, arcade.color.YELLOW, 12)
                        if died:
                            audio.play_sfx("enemy_death", volume=0.4)
                            t.remove_from_sprite_lists()
        elif el == "caballero":
            # Escudo Rúnico de Jock: invulnerable a ataques enemigos, proyectiles, trampas de dardos/fuego y jefe
            player.activate_runic_shield(duration=3.2)
            audio.play_sfx("special", volume=0.6)
            self.vfx.ring_burst(player.center_x, player.center_y, arcade.color.CYAN, count=22, speed=175)
            self.vfx.spawn_text("¡ESCUDO RÚNICO!", player.center_x, player.top + 14, arcade.color.CYAN, 12, lifetime=1.0)
            self.vfx.add_shake(4.5, 0.16)
            for enemy in list(self.enemy_list):
                dist = math.hypot(enemy.center_x - player.center_x, enemy.center_y - player.center_y)
                if 0 < dist < 135:
                    enemy.apply_knockback(player.center_x, player.center_y, 60, room.wall_list)
                    died = enemy.apply_element_hit("caballero", 15)
                    self.vfx.spawn_text(f"-{enemy.last_damage_taken}", enemy.center_x, enemy.top + 8, arcade.color.LIGHT_STEEL_BLUE, 11)
                    if died:
                        self.vfx.burst(enemy.center_x, enemy.center_y, arcade.color.CRIMSON, count=14, speed=160)
                        audio.play_sfx("enemy_death", volume=0.45)
                        self._handle_enemy_death(enemy, room)

        player.reset_special_cooldown()

    def _handle_enemy_death(self, enemy, room):
        """Gestiona la eliminación de un enemigo y mecánicas al morir (división de Slimes 1→2→4 y clones de Espejismo)."""
        is_clone = getattr(enemy, "is_mirage_clone", False)
        if enemy in self.enemy_list:
            enemy.remove_from_sprite_lists()
            if not is_clone:
                self.enemies_defeated += 1
                self.stage_enemies_defeated += 1
                # Reliquia Pasiva: Amuleto Vampírico cura +6 HP por enemigo real derrotado
                for p in self.player_list:
                    if p.is_alive and p.has_passive("amuleto_vampirico") and p.hp < p.max_hp:
                        before = p.hp
                        p.heal(6)
                        if p.hp > before:
                            self.vfx.spawn_text(f"+{p.hp - before} HP", p.center_x, p.top + 10, (255, 110, 130), 10, lifetime=0.7)
            else:
                self.vfx.burst(enemy.center_x, enemy.center_y, (165, 130, 255), count=10, speed=130, size=9)
                self.vfx.spawn_text("¡ILUSIÓN!", enemy.center_x, enemy.top + 10, (185, 155, 255), 11, lifetime=0.7)

        # Si cae un Diablillo de Espejismo original, desvanecer automáticamente su copia ilusoria
        clone = getattr(enemy, "active_clone", None)
        if clone is not None and clone in self.enemy_list:
            clone.hp = 0
            clone.remove_from_sprite_lists()
            self.vfx.burst(clone.center_x, clone.center_y, (236, 194, 82), count=10, speed=120, size=9)
            enemy.active_clone = None

        if hasattr(enemy, "spawn_split_children"):
            children = enemy.spawn_split_children(room=room)
            if children:
                self.vfx.ring_burst(enemy.center_x, enemy.center_y, (72, 235, 118), count=14, speed=155, size=11)
                self.vfx.spawn_text("¡SE DIVIDE!", enemy.center_x, enemy.top + 12, (110, 255, 145), 11, lifetime=0.85)
                for child in children:
                    self.enemy_list.append(child)
                    self.enemy_physics.append((child, arcade.PhysicsEngineSimple(child, room.wall_list)))

        # Drop garantizado de Reliquia Única + recompensa de oro al derrotar a un Mini-Boss!
        if getattr(enemy, "is_miniboss", False) and getattr(enemy, "drop_relic_id", None):
            mb_gold = 55 + 12 * max(0, self.stage - 1)
            self._grant_team_gold(mb_gold)
            drop_rid = enemy.drop_relic_id
            if drop_rid in RELIC_CATALOG:
                rx = max(TILE_SIZE * 2.0, min(room.pixel_width - TILE_SIZE * 2.0, enemy.center_x))
                ry = max(TILE_SIZE * 2.0, min(room.pixel_height - TILE_SIZE * 2.0, enemy.center_y))
                room.relic_pickups.append(RelicPickup(rx, ry, drop_rid))
                rcfg = RELIC_CATALOG[drop_rid]
                audio.play_sfx("victory", volume=0.62)
                self.vfx.ring_burst(rx, ry, rcfg["color"], count=26, speed=210, size=14)
                self.vfx.add_shake(7.0, 0.25)
                self.reward_banner.show(
                    f"¡{enemy.miniboss_name} DERROTADO! +{mb_gold}g y reliquia única: {rcfg['name']}",
                    duration=4.2,
                    color=rcfg["color"],
                )
                self._emit_net({"t": "sfx", "n": "victory", "v": 0.62})
                self._emit_net({"t": "banner", "m": f"¡{enemy.miniboss_name} DERROTADO! +{mb_gold}g · {rcfg['name']}", "d": 4.2, "c": list(rcfg["color"])})

    def _grant_team_gold(self, amount: int):
        """Otorga oro equilibrado a cada jugador del equipo (compensa cofres escasos en salas normales)."""
        if amount <= 0:
            return
        for p in self.player_list:
            p.add_gold(amount)
            if p.is_alive:
                self.vfx.spawn_text(f"+{amount}g", p.center_x, p.top + 16, arcade.color.GOLD, 11, lifetime=0.85)
        self.total_gold_earned += amount
        self.stage_gold_earned += amount

    def _finish_game(self, victory: bool):
        rooms_cleared = sum(1 for r in self.dungeon.rooms.values() if r.cleared)
        total_chests = sum(1 for r in self.dungeon.rooms.values() if r.chest is not None)
        stats = {
            "victory": victory,
            "stage": self.stage,
            "rooms_cleared": rooms_cleared,
            "total_rooms": len(self.dungeon.rooms),
            "enemies_defeated": self.enemies_defeated,
            "chests_opened": self.chests_opened,
            "total_chests": total_chests,
            "gold_earned": self.total_gold_earned,
        }
        self._broadcast_snapshot(view_mode="end", meta=stats)
        self.window.show_view(EndGameView(victory, stats, self.team_config, self.controllers, server=self.server))

    def _open_stage_summary(self):
        rooms_cleared = sum(1 for r in self.dungeon.rooms.values() if r.cleared)
        total_stage_chests = sum(1 for r in self.dungeon.rooms.values() if r.chest is not None)
        summary = {
            "stage": self.stage,
            "rooms_cleared": rooms_cleared,
            "total_rooms": len(self.dungeon.rooms),
            "stage_enemies": self.stage_enemies_defeated,
            "total_enemies": self.enemies_defeated,
            "stage_chests": self.stage_chests_opened,
            "total_stage_chests": total_stage_chests,
            "stage_gold": self.stage_gold_earned,
        }
        self._broadcast_snapshot(view_mode="stage_summary", meta=summary)
        self.window.show_view(StageSummaryView(self, summary))

    def _open_room_chest(self, room):
        if not room.chest or room.chest.state != "closed":
            return False
        gold, message = room.chest.open_chest(self.player_list)
        if gold > 0:
            self.chests_opened += 1
            self.stage_chests_opened += 1
            self.total_gold_earned += gold
            self.stage_gold_earned += gold
            audio.play_sfx("chest_open", volume=0.6)
            self.vfx.ring_burst(room.chest.center_x, room.chest.center_y, arcade.color.GOLD, count=18, speed=150)
            self.vfx.spawn_text(f"+{gold} ORO", room.chest.center_x, room.chest.top + 12, arcade.color.GOLD, 14, lifetime=1.1)
            self.reward_banner.show(message, duration=2.8, color=arcade.color.GOLD)
            self._emit_net({"t": "sfx", "n": "chest_open", "v": 0.6})
            self._emit_net({"t": "ring", "x": room.chest.center_x, "y": room.chest.center_y, "c": [255, 215, 0]})
            self._emit_net({"t": "banner", "m": message, "d": 2.8, "c": [255, 215, 0]})
            # Los cofres épicos de la Cámara del Tesoro Oculta sueltan Reliquia(s) Pasiva(s) garantizada(s)
            # En coop (2+ jugadores) suelta 2 pasivas distintas para que el equipo se reparta el botín!
            if room.chest.rarity == "epic" and room.room_type == "treasure":
                owned = set()
                for p in self.player_list:
                    owned.update(p.passive_relics)
                drop_count = 2 if len(self.player_list) >= 2 else 1
                dropped_names = []
                offsets = [(-54, -10), (54, -10)] if drop_count == 2 else [(54, -10)]
                for ox, oy in offsets:
                    rid = pick_random_relic_id(owned_ids=owned, prefer_kind="passive")
                    owned.add(rid)
                    rx = max(TILE_SIZE * 2.0, min(room.pixel_width - TILE_SIZE * 2.0, room.chest.center_x + ox))
                    ry = max(TILE_SIZE * 2.0, min(room.pixel_height - TILE_SIZE * 2.0, room.chest.center_y + oy))
                    room.relic_pickups.append(RelicPickup(rx, ry, rid))
                    self.vfx.ring_burst(rx, ry, RELIC_CATALOG[rid]["color"], count=16, speed=150, size=11)
                    dropped_names.append(RELIC_CATALOG[rid]["name"])
                self.reward_banner.show(
                    f"¡RELIQUIA PASIVA: {' + '.join(dropped_names)}! Pulsa [{controls.get_label('interact_p1')}]",
                    duration=3.8,
                    color=arcade.color.GOLD,
                )
            return True
        return False

    def _trigger_ash_ring_blast(self, player: AngelPlayer):
        """Dispara la explosión ardiente del Anillo de Ceniza (195px) contra enemigos y jefes."""
        if not self.dungeon:
            return
        player.pending_ash_ring_blast = False
        room = self.dungeon.current_room
        ash_radius = 195.0
        ash_dmg = max(40, int(round(player.damage * 2.2)))
        self.relic_blasts.append({
            "x": player.center_x,
            "y": player.center_y,
            "r": ash_radius,
            "t": 0.40,
            "dur": 0.40,
            "c": (255, 125, 42),
        })
        audio.play_sfx("explosion", volume=0.62)
        self.vfx.ring_burst(player.center_x, player.center_y, (255, 125, 42), count=24, speed=215, size=14)
        self.vfx.burst(player.center_x, player.center_y, (255, 225, 95), count=14, speed=165, size=11)
        self.vfx.spawn_text("¡EXPLOSIÓN DE CENIZA!", player.center_x, player.top + 22, (255, 165, 65), 12, lifetime=0.95)
        self.vfx.add_shake(6.5, 0.24)
        for enemy in list(self.enemy_list):
            if math.hypot(enemy.center_x - player.center_x, enemy.center_y - player.center_y) <= ash_radius:
                enemy.apply_knockback(player.center_x, player.center_y, 65, room.wall_list)
                died = enemy.apply_element_hit("fuego", ash_dmg)
                self.vfx.spawn_text(f"-{enemy.last_damage_taken}", enemy.center_x, enemy.top + 10, arcade.color.ORANGE, 12)
                if died:
                    self._handle_enemy_death(enemy, room)
        if self.boss_encounter:
            for target in list(self.boss_encounter.boss_list):
                if math.hypot(target.center_x - player.center_x, target.center_y - player.center_y) <= ash_radius + 40.0:
                    self.boss_encounter.try_damage_boss("fuego", ash_dmg, hit_sprite=target, vfx=self.vfx)

    def _damage_player(
        self,
        player: AngelPlayer,
        amount: int,
        burst_color=arcade.color.RED_ORANGE,
        shake: float = 4.5,
        source: str = "normal",
    ):
        dmg = player.take_damage(amount, source=source)
        if dmg > 0:
            audio.play_sfx("player_hit", volume=0.55)
            self.vfx.burst(player.center_x, player.center_y, burst_color, count=10, speed=125)
            self.vfx.spawn_text(f"-{dmg}", player.center_x, player.top + 10, arcade.color.RED_ORANGE, 13)
            self.vfx.add_shake(shake, 0.18)
            if player.pending_ash_ring_blast:
                self._trigger_ash_ring_blast(player)
        elif player.was_last_hit_blocked and player.block_feedback_cooldown <= 0:
            player.block_feedback_cooldown = 0.35
            audio.play_sfx("hit", volume=0.38)
            self.vfx.burst(player.center_x, player.center_y, arcade.color.CYAN, count=8, speed=125, size=10)
            self.vfx.spawn_text("¡BLOQUEADO!", player.center_x, player.top + 12, arcade.color.CYAN, 11)
        return dmg

    def _use_player_potion(self, player: AngelPlayer) -> bool:
        ok, msg, target = player.use_potion(self.player_list)
        if ok and target is not None:
            audio.play_sfx("heal", volume=0.55)
            self.vfx.ring_burst(target.center_x, target.center_y, arcade.color.SPRING_GREEN, count=14, speed=140, size=10)
            self.vfx.spawn_text(msg, target.center_x, target.top + 12, arcade.color.SPRING_GREEN, 13)
            return True
        if player.potions > 0 and msg:
            self.vfx.spawn_text(msg, player.center_x, player.top + 12, arcade.color.LIGHT_GRAY, 10)
        return False

    def _handle_mnemosiel_action(self, action: str | None):
        if not action:
            return
        base_dungeon = self.saved_stage7_dungeon or self.dungeon
        b_parent = getattr(base_dungeon, "boss_parent_coords", None)
        antechamber = base_dungeon.rooms.get(b_parent, self.dungeon.current_room) if base_dungeon else self.dungeon.current_room
        if action == "activate_quest" and self.mnemosiel_quest_state == "not_started":
            self.mnemosiel_quest_state = "active"
            if self.oblivion_labyrinth is None:
                self.oblivion_labyrinth = OblivionLabyrinth(stage=self.stage, num_players=len(self.player_list))
            if antechamber.oblivion_rift is None:
                rift = OblivionRiftPortal(14.3 * TILE_SIZE, 9.15 * TILE_SIZE, is_return=False)
                antechamber.oblivion_rift = rift
                antechamber.interactive_list.append(rift)
                self.vfx.ring_burst(rift.center_x, rift.center_y, (165, 120, 255), count=24, speed=185, size=14)
            audio.play_sfx("door_unlock", volume=0.65)
            self.reward_banner.show(
                "¡Grieta abierta! Entra al Laberinto del Olvido y recupera los 4 Fragmentos de Alma",
                duration=4.2,
                color=(165, 200, 255),
            )
        elif action == "unlock_orbs" and not self.memory_orbs_unlocked:
            self.mnemosiel_quest_state = "unlocked"
            self.memory_orbs_unlocked = True
            if antechamber.mnemosiel:
                antechamber.mnemosiel.set_unlocked(True)
                self.vfx.ring_burst(antechamber.mnemosiel.center_x, antechamber.mnemosiel.center_y, arcade.color.GOLD, count=30, speed=210, size=16)
            audio.play_sfx("victory", volume=0.75)
            self.reward_banner.show(
                "¡ORBES DE MEMORIA DESBLOQUEADOS! Ya puedes enfrentar y derrotar a Tabula",
                duration=4.5,
                color=arcade.color.GOLD,
            )

    def _enter_or_exit_labyrinth(self, rift: OblivionRiftPortal):
        """Cruza la Grieta Secreta hacia el Laberinto del Olvido o regresa con Mnemosiel."""
        audio.play_sfx("special", volume=0.65)
        if not rift.is_return:
            if self.oblivion_labyrinth is None:
                self.oblivion_labyrinth = OblivionLabyrinth(stage=self.stage, num_players=len(self.player_list))
            self.saved_stage7_dungeon = self.dungeon
            self.dungeon = self.oblivion_labyrinth
            self.dungeon.current_coords = (0, 0)
            self._load_current_room()
            for idx, p in enumerate(self.player_list):
                p.center_x = SCREEN_WIDTH / 2 + (idx - 1) * 32
                p.center_y = SCREEN_HEIGHT / 2 - 40
            self.reward_banner.show(
                f"LABERINTO DEL OLVIDO — Recupera los Fragmentos de Alma ({self.oblivion_labyrinth.souls_collected}/{self.oblivion_labyrinth.total_souls})",
                duration=4.0,
                color=(150, 225, 255),
            )
        else:
            if self.saved_stage7_dungeon is not None:
                self.dungeon = self.saved_stage7_dungeon
                self.saved_stage7_dungeon = None
                self._load_current_room()
                for idx, p in enumerate(self.player_list):
                    p.center_x = 12.6 * TILE_SIZE + (idx - 1) * 28
                    p.center_y = 7.4 * TILE_SIZE
                souls = self.oblivion_labyrinth.souls_collected if self.oblivion_labyrinth else 0
                tot = OblivionLabyrinth.TOTAL_SOULS
                if souls >= tot and not self.memory_orbs_unlocked:
                    self.reward_banner.show(
                        f"¡Regresaste con los {souls}/{tot} Fragmentos! Habla con Mnemosiel para desbloquear los Orbes",
                        duration=4.2,
                        color=arcade.color.LIME_GREEN,
                    )
                else:
                    self.reward_banner.show(
                        f"De vuelta en las antesalas del Abismo (Fragmentos: {souls}/{tot})",
                        duration=2.6,
                        color=arcade.color.CYAN,
                    )

    def _try_pickup_relic(self, room, trigger_player: AngelPlayer | None = None) -> bool:
        for rp in list(room.relic_pickups):
            picker = trigger_player if (
                trigger_player is not None
                and trigger_player.is_alive
                and math.hypot(trigger_player.center_x - rp.base_x, trigger_player.center_y - rp.base_y) <= rp.PICKUP_RADIUS
            ) else rp.get_nearby_player(self.player_list)
            if picker is None:
                continue
            old_rid, msg = picker.equip_relic(rp.relic_id)
            if "Ya " in msg:
                self.reward_banner.show(msg, duration=1.8, color=arcade.color.LIGHT_GRAY)
                return True
            rx, ry = rp.base_x, rp.base_y
            rp.remove_from_sprite_lists()
            if old_rid:
                room.relic_pickups.append(RelicPickup(rx, ry, old_rid))
            audio.play_sfx("chest_open", volume=0.6)
            col = RELIC_CATALOG[rp.relic_id]["color"]
            self.vfx.ring_burst(picker.center_x, picker.center_y, col, count=18, speed=165, size=11)
            self.reward_banner.show(msg, duration=3.0, color=col)
            self._emit_net({"t": "sfx", "n": "chest_open", "v": 0.6})
            self._emit_net({"t": "banner", "m": msg, "d": 3.0, "c": list(col)})
            return True
        return False

    def _try_interact(self, trigger_player: AngelPlayer | None = None) -> bool:
        room = self.dungeon.current_room
        if room.chest and room.chest.state == "closed" and room.chest.is_player_nearby(self.player_list):
            if self._open_room_chest(room):
                return True

        if room.relic_pickups and self._try_pickup_relic(room, trigger_player=trigger_player):
            return True

        if room.mnemosiel and room.mnemosiel.is_player_nearby(self.player_list):
            souls = self.oblivion_labyrinth.souls_collected if self.oblivion_labyrinth else 0
            tot = OblivionLabyrinth.TOTAL_SOULS
            if self.mnemosiel_quest_state == "not_started":
                self.mnemosiel_dialogue.open_pages(MNEMOSIELD_INTRO_PAGES, on_complete_action="activate_quest")
            elif self.mnemosiel_quest_state == "active" and souls >= tot:
                self.mnemosiel_dialogue.open_pages(MNEMOSIELD_TURNIN_PAGES, on_complete_action="unlock_orbs")
            elif self.mnemosiel_quest_state == "active":
                self.mnemosiel_dialogue.open_pages([(
                    f"MNEMOSIEL — FRAGMENTOS DE ALMA ({souls}/{tot})",
                    f"Aún faltan {tot - souls} Fragmentos de Alma en el Laberinto del Olvido.\n\n"
                    "Cruza la Grieta violeta a mi lado, derrota a los espíritus corruptos encadenados que "
                    "custodian cada cámara y tráeme los 4 fragmentos. Solo entonces despertarán los Orbes de Memoria.",
                )])
            else:
                self.mnemosiel_dialogue.open_pages([(
                    "MNEMOSIEL — SELLO DE LA ANÁMNESIS ACTIVO",
                    "El Sello de la Anámnesis arde contigo. Los Orbes de Memoria despertarán frente a Tabula.\n\n"
                    "Aun en cadenas sigo siendo su sirviente fiel... dale a mi señor la verdad que nunca quiso recordar.",
                )])
            self.keys_pressed.clear()
            return True

        if room.oblivion_rift and room.oblivion_rift.is_player_nearby(self.player_list):
            self._enter_or_exit_labyrinth(room.oblivion_rift)
            return True

        if room.lore_plaque and room.lore_plaque.is_player_nearby(self.player_list):
            self.lore_plaque_overlay.open_for_stage(self.stage)
            self.keys_pressed.clear()
            return True

        if room.shopkeeper:
            nearby_player = room.shopkeeper.get_nearby_player(self.player_list)
            if nearby_player is not None:
                idx = list(self.player_list).index(nearby_player)
                self.window.show_view(ShopView(self, initial_player_idx=idx))
                return True

        if trigger_player is not None:
            return self._use_player_potion(trigger_player)
        return False

    def _update_inputs(self):
        for player in self.player_list:
            if player.input_type == "kb1":
                if self.lore_plaque_overlay.is_open or self.stage_welcome.is_active or self.mnemosiel_dialogue.is_open:
                    player.set_movement(0, 0)
                else:
                    dx = (1 if arcade.key.D in self.keys_pressed else 0) - (1 if arcade.key.A in self.keys_pressed else 0)
                    dy = (1 if arcade.key.W in self.keys_pressed else 0) - (1 if arcade.key.S in self.keys_pressed else 0)
                    player.set_movement(dx, dy)
            elif player.input_type == "kb2":
                dx = (1 if arcade.key.RIGHT in self.keys_pressed else 0) - (1 if arcade.key.LEFT in self.keys_pressed else 0)
                dy = (1 if arcade.key.UP in self.keys_pressed else 0) - (1 if arcade.key.DOWN in self.keys_pressed else 0)
                player.set_movement(dx, dy)
            elif player.input_type == "net":
                inp = self._net_inputs.get(player.player_id)
                if inp:
                    player.set_movement(inp["dx"], inp["dy"])
                    if inp.get("sh"):
                        self._shoot_spell(player, inp["ax"], inp["ay"])
                        inp["sh"] = False
                    if inp.get("sp"):
                        self._use_special_ability(player, inp["ax"], inp["ay"])
                        inp["sp"] = False
                    if inp.get("rl"):
                        self._use_active_relic(player, inp["ax"], inp["ay"])
                        inp["rl"] = False
                    if inp.get("it"):
                        room = self.dungeon.current_room
                        if room.chest and room.chest.state == "closed" and room.chest.is_player_nearby(self.player_list):
                            self._open_room_chest(room)
                        elif room.relic_pickups and self._try_pickup_relic(room, trigger_player=player):
                            pass
                        elif room.oblivion_rift and room.oblivion_rift.is_player_nearby(self.player_list):
                            self._enter_or_exit_labyrinth(room.oblivion_rift)
                        else:
                            self._use_player_potion(player)
                        inp["it"] = False
                    if inp.get("pt"):
                        self._use_player_potion(player)
                        inp["pt"] = False
                else:
                    player.set_movement(0, 0)
            elif player.controller:
                ctrl = player.controller
                lx = ctrl.leftx if abs(ctrl.leftx) > CONTROLLER_DEADZONE else 0
                ly = -ctrl.lefty if abs(ctrl.lefty) > CONTROLLER_DEADZONE else 0
                player.set_movement(lx, ly)

                rx = ctrl.rightx if abs(ctrl.rightx) > CONTROLLER_DEADZONE else 0
                ry = -ctrl.righty if abs(ctrl.righty) > CONTROLLER_DEADZONE else 0
                aim_x = player.center_x + (rx if (rx != 0 or ry != 0) else player.aim_dx) * 120
                aim_y = player.center_y + (ry if (rx != 0 or ry != 0) else player.aim_dy) * 120

                if rx != 0 or ry != 0:
                    self._shoot_spell(player, aim_x, aim_y)
                elif ctrl.a or getattr(ctrl, "righttrigger", 0.0) > 0.55:
                    self._shoot_spell(player, aim_x, aim_y)
                if ctrl.b:
                    self._use_special_ability(player, aim_x, aim_y)
                if getattr(ctrl, "rightshoulder", False) or getattr(ctrl, "leftshoulder", False):
                    self._use_active_relic(player, aim_x, aim_y)
                if getattr(ctrl, "x", False) and self.interact_cooldown <= 0:
                    self.interact_cooldown = 0.35
                    self._try_interact(trigger_player=player)
                if getattr(ctrl, "y", False) and self.interact_cooldown <= 0:
                    self.interact_cooldown = 0.35
                    self._use_player_potion(player)
                if getattr(ctrl, "start", False) and self.interact_cooldown <= 0:
                    self.interact_cooldown = 0.35
                    self.window.show_view(PauseView(self))
                    return

    def _get_nearest_alive_player(self, x: float, y: float):
        alive = [p for p in self.player_list if p.is_alive]
        if not alive:
            return None
        return min(alive, key=lambda p: math.hypot(p.center_x - x, p.center_y - y))

    def on_draw(self):
        self.clear()
        room = self.dungeon.current_room

        # Cámara del mundo (sigue al equipo en salas grandes + escalado TV/F11 + screen shake)
        if hasattr(self.window, "apply_viewport_to_camera"):
            self.window.apply_viewport_to_camera(self.world_camera)
            self.window.apply_viewport_to_camera(self.ui_camera)
        ox, oy = self.vfx.shake_offset
        self.world_camera.position = (self.cam_x + ox, self.cam_y + oy)
        self.world_camera.use()

        # Dibujar elementos del mapa y decoración
        room.floor_list.draw()
        room.shadow_list.draw()
        room.door_triggers.draw()
        room.wall_list.draw()
        room.decor_list.draw()
        room.interactive_list.draw()
        room.relic_pickups.draw()

        # Clones explosivos de la Capa del Eclipse + ondas expansivas de Nova / Anillo de Ceniza
        for b in self.relic_blasts:
            prog = 1.0 - max(0.0, b["t"] / max(0.01, b["dur"]))
            rad = 28.0 + prog * (b["r"] - 28.0)
            fade = max(0.0, 1.0 - prog)
            c = b["c"]
            arcade.draw_circle_filled(b["x"], b["y"], rad, (c[0], c[1], c[2], int(115 * fade)))
            arcade.draw_circle_outline(b["x"], b["y"], rad, (255, 235, 130, int(245 * fade)), max(2.5, 9.0 * fade))
            arcade.draw_circle_outline(b["x"], b["y"], rad * 0.72, (255, 110, 35, int(215 * fade)), max(2.0, 6.0 * fade))
        for dc in self.eclipse_decoys:
            r = 22.0 + (1.0 - max(0.0, dc["t"] / 0.60)) * 34.0
            arcade.draw_circle_filled(dc["x"], dc["y"], 22, (72, 46, 132, 165))
            arcade.draw_circle_outline(dc["x"], dc["y"], r, (236, 194, 82, 225), 2.5)

        # Dibujar trampas y Jefe
        self.crusher_list.draw()
        self.arrow_trap_list.draw()
        self.trap_projectile_list.draw()
        self.fireball_list.draw()
        for fbar in self.firebar_list:
            fbar.draw()
        if self.boss_encounter:
            self.boss_encounter.draw()
        if self.boss_portal:
            self.boss_portal_list.draw()
            self.boss_portal.draw_overlay(self.player_list)

        for enemy in self.enemy_list:
            enemy.draw_telegraph()
        self.enemy_list.draw()
        self.enemy_projectile_list.draw()  # Dibujar proyectiles de los artilleros/francotiradores/arcanistas
        self.spell_list.draw()
        for beam in self.beam_list:
            beam.draw()
        self.companion_list.draw()
        self.player_list.draw()
        self.vfx.draw()

        for player in self.player_list:
            player.draw_hp_bar()
        for enemy in self.enemy_list:
            enemy.draw_hp_bar()

        if room.chest:
            room.chest.draw_prompt(self.player_list)
        if room.shopkeeper:
            room.shopkeeper.draw_overlay(self.player_list)
        if room.lore_plaque:
            room.lore_plaque.draw_overlay(self.player_list)
        if room.mnemosiel:
            souls = self.oblivion_labyrinth.souls_collected if self.oblivion_labyrinth else 0
            room.mnemosiel.draw_overlay(
                self.player_list,
                quest_state=self.mnemosiel_quest_state,
                collected=souls,
                total=OblivionLabyrinth.TOTAL_SOULS,
            )
        if room.oblivion_rift:
            room.oblivion_rift.draw_overlay(self.player_list)
        if room.soul_fragment:
            room.soul_fragment.draw_overlay()
        for rp in room.relic_pickups:
            rp.draw_overlay(self.player_list)

        # Cámara fija de UI (HUD gráfico, minimapa, banners y fade de transición)
        self.ui_camera.position = (SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        self.ui_camera.use()

        if self.time_slow_timer > 0:
            arcade.draw_lbwh_rectangle_filled(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT, (40, 145, 195, 36))

        if self.hud:
            self.hud.draw(self.player_list, self.dungeon, len(self.enemy_list))

        # Barra de vida dedicada de Mini-Boss en la parte inferior de la pantalla
        active_mb = next((e for e in self.enemy_list if getattr(e, "is_miniboss", False)), None)
        if active_mb is not None and active_mb.hp > 0:
            bar_w, bar_h = 390, 14
            left = SCREEN_WIDTH / 2 - bar_w / 2
            mcol = active_mb.miniboss_color
            arcade.draw_lbwh_rectangle_filled(left - 6, 10, bar_w + 12, bar_h + 24, (18, 12, 26, 215))
            arcade.draw_lbwh_rectangle_filled(left, 14, bar_w, bar_h, (58, 18, 32))
            arcade.draw_lbwh_rectangle_filled(left, 14, bar_w * (active_mb.hp / max(1, active_mb.max_hp)), bar_h, mcol)
            arcade.draw_lbwh_rectangle_outline(left, 14, bar_w, bar_h, arcade.color.WHITE, 1.8)
            self.miniboss_bar_title.text = f"MINI-BOSS — {active_mb.miniboss_name} ({active_mb.hp}/{active_mb.max_hp})"
            self.miniboss_bar_title.color = mcol
            self.miniboss_bar_title.draw()

        self.reward_banner.draw()
        self.stage_welcome.draw()
        self.lore_plaque_overlay.draw()
        self.mnemosiel_dialogue.draw()

        if self.test_mode:
            arcade.draw_lbwh_rectangle_filled(6, 7, 368, 21, (14, 28, 22, 205))
            arcade.draw_lbwh_rectangle_outline(6, 7, 368, 21, arcade.color.SPRING_GREEN, 1.2)
            self.test_badge_label.draw()

        if self.room_fade_alpha > 1.0:
            arcade.draw_lbwh_rectangle_filled(
                0,
                0,
                SCREEN_WIDTH,
                SCREEN_HEIGHT,
                (10, 8, 16, int(min(255, self.room_fade_alpha))),
            )

    def _test_jump_miniboss(self):
        """En modo prueba (--test), pulsa B para ir directo al Salón de Mini-Boss del stage actual."""
        if not self.test_mode or not self.dungeon:
            return
        if not self.dungeon.miniboss_coords:
            self.reward_banner.show(
                f"Stage {self.stage}: sin Mini-Boss por ahora (disponibles en Stages 1–5)",
                duration=2.6,
                color=arcade.color.LIGHT_GRAY,
            )
            return
        self.dungeon.current_coords = self.dungeon.miniboss_coords
        self._load_current_room(entered_from="N")
        room = self.dungeon.current_room
        for idx, p in enumerate(self.player_list):
            p.center_x = room.pixel_width / 2.0 + (idx - 1) * 28
            p.center_y = TILE_SIZE * 2.2
        self._snap_camera(room)

    def _test_spawn_next_relic(self):
        """En modo prueba (--test), pulsa R para soltar la siguiente reliquia del catálogo junto a P1."""
        if not self.test_mode or not self.player_list or not self.dungeon:
            return
        room = self.dungeon.current_room
        p1 = self.player_list[0]
        rid = ALL_RELIC_IDS[self._test_relic_cycle_idx % len(ALL_RELIC_IDS)]
        self._test_relic_cycle_idx += 1
        rx = max(TILE_SIZE * 1.6, min(room.pixel_width - TILE_SIZE * 1.6, p1.center_x + 48))
        ry = max(TILE_SIZE * 1.6, min(room.pixel_height - TILE_SIZE * 1.6, p1.center_y))
        room.relic_pickups.append(RelicPickup(rx, ry, rid))
        cfg = RELIC_CATALOG[rid]
        self.vfx.ring_burst(rx, ry, cfg["color"], count=14, speed=140, size=10)
        self.reward_banner.show(
            f"[TEST] Reliquia invocada: {cfg['name']} — acércate y pulsa [{controls.get_label('interact_p1')}]",
            duration=2.8,
            color=cfg["color"],
        )

    def _test_full_heal(self):
        """En modo prueba (--test), restaura al 100% la vida de todos los jugadores al pulsar H."""
        if not self.test_mode or not self.player_list:
            return
        for p in self.player_list:
            p.hp = p.max_hp
            p.alpha = 255
            p.invuln_timer = 0.4
            self.vfx.ring_burst(p.center_x, p.center_y, arcade.color.SPRING_GREEN, count=18, speed=155, size=11)
            self.vfx.spawn_text("¡VIDA 100%!", p.center_x, p.top + 14, arcade.color.SPRING_GREEN, 13)
        audio.play_sfx("heal", volume=0.6)
        self.reward_banner.show("MODO PRUEBA: Vida restaurada al máximo [H]", duration=1.8, color=arcade.color.SPRING_GREEN)

    def _test_jump_stage(self, target_stage: int):
        """En modo prueba (--test), salta directo al Stage indicado frente a la puerta del jefe."""
        if not self.test_mode:
            return
        self.stage = max(1, target_stage)
        self.stage_enemies_defeated = 0
        self.stage_chests_opened = 0
        self.stage_gold_earned = 0
        self.boss_portal = None
        self.boss_portal_list = arcade.SpriteList()
        self.boss_encounter = None
        self.lore_plaque_overlay.close()
        self.mnemosiel_dialogue.close_immediate()
        self.mnemosiel_quest_state = "not_started"
        self.memory_orbs_unlocked = False
        self.oblivion_labyrinth = None
        self.saved_stage7_dungeon = None
        self.vfx.clear()

        for p in self.player_list:
            p.hp = p.max_hp
            p.alpha = 255
            p.reset_stage_potion_limit()

        self.dungeon = Dungeon(stage=self.stage, num_players=len(self.player_list))
        if self.start_at_boss_door:
            self.dungeon.current_coords = self.dungeon.boss_parent_coords
            parent_room = self.dungeon.current_room
            parent_room.enemy_spawns = []
            parent_room.unlock_doors()
        self._load_current_room()
        if self.start_at_boss_door:
            for idx, p in enumerate(self.player_list):
                p.center_x = SCREEN_WIDTH / 2 + (idx - 1) * 36
                p.center_y = SCREEN_HEIGHT - TILE_SIZE * 2.4
        self.stage_welcome.show(self.stage)
        self._emit_net({"t": "welcome", "stage": self.stage})
        self._broadcast_snapshot()

    def _enforce_test_mode_immortality(self):
        """Evita morir en modo prueba: si algún golpe/instakill deja HP en 0, salva en 1 HP con aviso."""
        if not self.test_mode or not self.player_list:
            return
        for p in self.player_list:
            if p.hp <= 0:
                p.hp = 1
                p.alpha = 255
                p.invuln_timer = 0.85
                self.vfx.ring_burst(p.center_x, p.center_y, arcade.color.SPRING_GREEN, count=14, speed=140, size=10)
                self.vfx.spawn_text("¡SALVADO (MODO PRUEBA)!", p.center_x, p.top + 18, arcade.color.SPRING_GREEN, 12, lifetime=1.1)

    def on_update(self, delta_time: float):
        if (self.lore_plaque_overlay.is_open or self.stage_welcome.is_active or self.mnemosiel_dialogue.is_open) and self.server is None:
            self.stage_welcome.update(delta_time)
            if self.interact_cooldown > 0:
                self.interact_cooldown = max(0.0, self.interact_cooldown - delta_time)
            else:
                # Permitir cerrar carteles y avanzar diálogos desde el sillón con cualquier mando Xbox (A/B/Start)
                for ctrl in self.controllers:
                    if not ctrl:
                        continue
                    if getattr(ctrl, "a", False) or getattr(ctrl, "start", False):
                        self.interact_cooldown = 0.35
                        if self.mnemosiel_dialogue.is_open:
                            act = self.mnemosiel_dialogue.advance()
                            self._handle_mnemosiel_action(act)
                        elif self.stage_welcome.is_active:
                            self.stage_welcome.dismiss()
                        elif self.lore_plaque_overlay.is_open:
                            self.lore_plaque_overlay.close()
                        break
                    if getattr(ctrl, "b", False) and self.mnemosiel_dialogue.is_open:
                        self.interact_cooldown = 0.35
                        self.mnemosiel_dialogue.prev_page()
                        break
            return

        self._enforce_test_mode_immortality()
        for p in self.player_list:
            if getattr(p, "pending_ash_ring_blast", False):
                self._trigger_ash_ring_blast(p)
        if not any(p.is_alive for p in self.player_list):
            self._finish_game(victory=False)
            return

        room = self.dungeon.current_room
        self._poll_network()
        self.reward_banner.update(delta_time)
        self.stage_welcome.update(delta_time)
        self.vfx.update(delta_time)
        if self.room_fade_alpha > 0:
            self.room_fade_alpha = max(0.0, self.room_fade_alpha - 950.0 * delta_time)
        if self.interact_cooldown > 0:
            self.interact_cooldown = max(0.0, self.interact_cooldown - delta_time)
        self._update_inputs()

        for player, engine in self.player_physics:
            player.update_timers(delta_time)
            engine.update()
            # Daño de embestida del Sombrero de la Estampida al arrollar enemigos y jefes (respetando inmunidades)
            if player.stampede_timer > 0 and player.is_alive:
                st_dmg = max(28, int(round(player.damage * 2.2)))
                for enemy in list(self.enemy_list):
                    eid = id(enemy)
                    if eid in player.stampede_hit_ids:
                        continue
                    if math.hypot(enemy.center_x - player.center_x, enemy.center_y - player.center_y) < 44.0:
                        player.stampede_hit_ids.add(eid)
                        enemy.apply_knockback(player.center_x, player.center_y, 54, room.wall_list)
                        died = enemy.apply_element_hit(player.element, st_dmg)
                        audio.play_sfx("hit", volume=0.45)
                        self.vfx.burst(enemy.center_x, enemy.center_y, (255, 195, 75), count=10, speed=150, size=10)
                        self.vfx.spawn_text(f"-{enemy.last_damage_taken} ¡IMPACTO!", enemy.center_x, enemy.top + 10, arcade.color.GOLD, 12)
                        if died:
                            self._handle_enemy_death(enemy, room)
                if self.boss_encounter:
                    for target in list(self.boss_encounter.boss_list):
                        tid = id(target)
                        if tid in player.stampede_hit_ids:
                            continue
                        if math.hypot(target.center_x - player.center_x, target.center_y - player.center_y) < 62.0:
                            player.stampede_hit_ids.add(tid)
                            _, dealt, blocked = self.boss_encounter.try_damage_boss(player.element, st_dmg, hit_sprite=target, vfx=self.vfx)
                            if blocked:
                                btxt = getattr(self.boss_encounter, "last_block_label", "¡INMUNE!")
                                self.vfx.spawn_text(btxt, target.center_x, target.center_y + 18, arcade.color.CYAN, 11)
                            elif dealt > 0:
                                audio.play_sfx("hit", volume=0.45)
                                self.vfx.burst(target.center_x, target.center_y, (255, 195, 75), count=12, speed=160, size=11)
                                self.vfx.spawn_text(f"-{dealt} ¡IMPACTO!", target.center_x, target.center_y + 18, arcade.color.GOLD, 13)

            # Orbes solares orbitantes de la Corona de Órbita (enemigos + jefes respetando inmunidades)
            if player.is_alive and player.has_passive("corona_orbita"):
                for ox, oy in player.get_orbit_orb_positions():
                    for enemy in list(self.enemy_list):
                        eid = id(enemy)
                        if eid in player.orbit_hit_cooldowns:
                            continue
                        if math.hypot(enemy.center_x - ox, enemy.center_y - oy) < 28.0:
                            player.orbit_hit_cooldowns[eid] = 0.55
                            died = enemy.apply_element_hit("fuego", 14)
                            self.vfx.burst(ox, oy, (255, 224, 96), count=6, speed=95, size=8, lifetime=0.2)
                            self.vfx.spawn_text(f"-{enemy.last_damage_taken}", enemy.center_x, enemy.top + 8, arcade.color.GOLD, 10)
                            if died:
                                self._handle_enemy_death(enemy, room)
                    if self.boss_encounter:
                        for target in list(self.boss_encounter.boss_list):
                            tid = id(target)
                            if tid in player.orbit_hit_cooldowns:
                                continue
                            if math.hypot(target.center_x - ox, target.center_y - oy) < 46.0:
                                player.orbit_hit_cooldowns[tid] = 0.65
                                _, dealt, blocked = self.boss_encounter.try_damage_boss("fuego", 14, hit_sprite=target, vfx=self.vfx)
                                if not blocked and dealt > 0:
                                    self.vfx.burst(ox, oy, (255, 224, 96), count=6, speed=95, size=8, lifetime=0.2)
                                    self.vfx.spawn_text(f"-{dealt}", target.center_x, target.center_y + 14, arcade.color.GOLD, 11)

        for rp in room.relic_pickups:
            rp.update_pickup(delta_time)

        if self.relic_blasts:
            self.relic_blasts = [b for b in self.relic_blasts if (b.__setitem__("t", b["t"] - delta_time) or b["t"] > 0)]

        # Actualizar clones explosivos de la Capa del Eclipse
        if self.eclipse_decoys:
            alive_decoys = []
            for dc in self.eclipse_decoys:
                dc["t"] -= delta_time
                if dc["t"] <= 0:
                    audio.play_sfx("explosion", volume=0.55)
                    self.vfx.ring_burst(dc["x"], dc["y"], (236, 194, 82), count=20, speed=195, size=12)
                    self.vfx.add_shake(5.5, 0.2)
                    for enemy in list(self.enemy_list):
                        if math.hypot(enemy.center_x - dc["x"], enemy.center_y - dc["y"]) <= 135.0:
                            enemy.apply_knockback(dc["x"], dc["y"], 46, room.wall_list)
                            if enemy.apply_element_hit("oscuridad", dc["dmg"]):
                                self._handle_enemy_death(enemy, room)
                    if self.boss_encounter:
                        for target in list(self.boss_encounter.boss_list):
                            if math.hypot(target.center_x - dc["x"], target.center_y - dc["y"]) <= 165.0:
                                _, dealt, blocked = self.boss_encounter.try_damage_boss("oscuridad", dc["dmg"], hit_sprite=target, vfx=self.vfx)
                                if not blocked and dealt > 0:
                                    self.vfx.spawn_text(f"-{dealt}", target.center_x, target.center_y + 16, arcade.color.GOLD, 13)
                else:
                    alive_decoys.append(dc)
            self.eclipse_decoys = alive_decoys

        # Ralentización temporal del Reloj de Arena de Aión
        enemy_dt = delta_time
        enemy_time_scale = 1.0
        if self.time_slow_timer > 0:
            self.time_slow_timer = max(0.0, self.time_slow_timer - delta_time)
            enemy_time_scale = 0.38
            enemy_dt = delta_time * enemy_time_scale

        # Seguimiento suave de cámara tipo Binding of Isaac en salas grandes/largas
        tx_cam, ty_cam = self._compute_camera_target(room)
        smooth = min(1.0, delta_time * 9.0)
        self.cam_x += (tx_cam - self.cam_x) * smooth
        self.cam_y += (ty_cam - self.cam_y) * smooth

        # Sujeción suave en coop local (2+ jugadores en la misma PC) para que nadie quede fuera de pantalla en salas grandes
        if room.pixel_width > SCREEN_WIDTH or room.pixel_height > SCREEN_HEIGHT:
            local_alive = [p for p in self.player_list if p.is_alive and p.input_type != "net"]
            if len(local_alive) >= 2:
                min_x = self.cam_x - SCREEN_WIDTH / 2.0 + 36.0
                max_x = self.cam_x + SCREEN_WIDTH / 2.0 - 36.0
                min_y = self.cam_y - SCREEN_HEIGHT / 2.0 + 36.0
                max_y = self.cam_y + SCREEN_HEIGHT / 2.0 - 36.0
                for lp in local_alive:
                    lp.center_x = max(min_x, min(max_x, lp.center_x))
                    lp.center_y = max(min_y, min(max_y, lp.center_y))

        self.spell_list.update(delta_time)
        if enemy_time_scale < 1.0:
            for ep in self.enemy_projectile_list:
                ep.center_x += ep.change_x * enemy_time_scale
                ep.center_y += ep.change_y * enemy_time_scale
                ep.trail_timer += enemy_dt
        else:
            self.enemy_projectile_list.update(delta_time)
        for beam in list(self.beam_list):
            if not beam.update(delta_time):
                self.beam_list.remove(beam)

        for comp in self.companion_list:
            comp.update_ai(delta_time, self.enemy_list, on_kill=lambda e, r=room: self._handle_enemy_death(e, r))

        # Actualizar trampas
        for crusher in self.crusher_list:
            crusher.update_trap(delta_time, room.wall_list)
        for box in self.arrow_trap_list:
            box.update_trap(delta_time, self.trap_projectile_list)
        for fb in self.fireball_list:
            fb.update_trap(delta_time, room.wall_list, vfx=self.vfx)
        for fbar in self.firebar_list:
            fbar.update_trap(delta_time)
        self.trap_projectile_list.update(delta_time)

        # Actualizar Jefe Final
        if self.boss_encounter:
            self.boss_encounter.update(
                delta_time,
                self.player_list,
                wall_list=room.wall_list,
                vfx=self.vfx,
                spell_list=self.spell_list,
            )
            boss_banner = self.boss_encounter.pop_banner()
            if boss_banner:
                self.reward_banner.show(boss_banner[0], duration=2.4, color=boss_banner[1])
            for comp in self.companion_list:
                comp.update_ai(delta_time, self.boss_encounter.tentacle_list)
            if self.boss_encounter.is_defeated:
                room.unlock_doors()
                self.boss_encounter = None
                # Revivir aliados caídos con 35% HP para que todo el equipo cruce al siguiente nivel
                for p in self.player_list:
                    if not p.is_alive:
                        p.hp = max(1, int(p.max_hp * 0.35))
                        p.alpha = 255
                is_final_campaign_boss = self.stage >= TOTAL_CAMPAIGN_STAGES
                self.boss_portal = BossExitPortal(next_stage=0 if is_final_campaign_boss else self.stage + 1)
                self.boss_portal_list = arcade.SpriteList()
                self.boss_portal_list.append(self.boss_portal)
                audio.play_sfx("victory" if is_final_campaign_boss else "door_unlock", volume=0.7)
                audio.play_music("bgm_dungeon")
                self.vfx.ring_burst(self.boss_portal.center_x, self.boss_portal.center_y, arcade.color.GOLD, count=26, speed=200, size=16)

                # Recompensa de oro por vencer al Jefe de Stage + Reliquia(s) Activa(s) garantizada(s)!
                boss_gold = 80 + 15 * max(0, self.stage - 1)
                self._grant_team_gold(boss_gold)
                if not is_final_campaign_boss:
                    stage_boss_active_drops = {
                        1: "capa_eclipse",      # Umbrael -> Capa del Eclipse
                        2: "grimoire_nova",     # Cineris -> Grimorio de la Nova
                        3: "reloj_arena_aion",  # Aión -> Reloj de Arena de Aión
                        6: "espejo_aporia",     # Aporía -> Espejo de Aporía
                    }
                    owned_act = {p.active_relic_id for p in self.player_list if p.active_relic_id}
                    primary_rid = stage_boss_active_drops.get(
                        self.stage,
                        pick_random_relic_id(owned_ids=owned_act, prefer_kind="active"),
                    )
                    owned_act.add(primary_rid)
                    drop_ids = [primary_rid]
                    if len(self.player_list) >= 2:
                        drop_ids.append(pick_random_relic_id(owned_ids=owned_act, prefer_kind="active"))
                    positions = [(SCREEN_WIDTH / 2.0 - 52, SCREEN_HEIGHT / 2.0 - 40), (SCREEN_WIDTH / 2.0 + 52, SCREEN_HEIGHT / 2.0 - 40)] if len(drop_ids) == 2 else [(SCREEN_WIDTH / 2.0, SCREEN_HEIGHT / 2.0 - 40)]
                    names = []
                    for (rx, ry), rid in zip(positions, drop_ids):
                        room.relic_pickups.append(RelicPickup(rx, ry, rid))
                        rcfg = RELIC_CATALOG[rid]
                        self.vfx.ring_burst(rx, ry, rcfg["color"], count=22, speed=180, size=13)
                        names.append(rcfg["name"])
                    self.reward_banner.show(
                        f"¡Jefe derrotado! +{boss_gold}g · Activa: {' + '.join(names)} (recógela con [{controls.get_label('interact_p1')}])",
                        duration=4.8,
                        color=RELIC_CATALOG[drop_ids[0]]["color"],
                    )
                else:
                    self.reward_banner.show(
                        "¡TABULA HA CAÍDO! Todos al Portal de Ascensión para reclamar la VICTORIA FINAL",
                        duration=5.0,
                        color=arcade.color.GOLD,
                    )

        # Puerta Grande detrás del Jefe: requiere a todos los jugadores dentro para descender (o Victoria Final en Stage 7)
        if self.boss_portal:
            self.boss_portal.update_portal(delta_time)
            if self.boss_portal.all_players_inside(self.player_list):
                if self.stage >= TOTAL_CAMPAIGN_STAGES:
                    self._finish_game(victory=True)
                else:
                    self._open_stage_summary()
                return

        # Destruir flechas de trampas que chocan con muros o salen de la sala
        for arrow in list(self.trap_projectile_list):
            if (
                arcade.check_for_collision_with_list(arrow, room.wall_list)
                or arrow.center_x < 0 or arrow.center_x > room.pixel_width
                or arrow.center_y < 0 or arrow.center_y > room.pixel_height
            ):
                arrow.remove_from_sprite_lists()

        # Colisiones de proyectiles enemigos (magos/artilleros) con muros y jugadores
        for e_proj in list(self.enemy_projectile_list):
            if e_proj.trail_timer >= 0.06:
                e_proj.trail_timer = 0.0
                self.vfx.burst(e_proj.center_x, e_proj.center_y, arcade.color.ORANGE_RED, count=1, speed=35, size=8, lifetime=0.18)
            if (
                arcade.check_for_collision_with_list(e_proj, room.wall_list)
                or e_proj.center_x < 0 or e_proj.center_x > room.pixel_width
                or e_proj.center_y < 0 or e_proj.center_y > room.pixel_height
            ):
                e_proj.remove_from_sprite_lists()
                continue

            for player in self.player_list:
                if player.is_alive and arcade.check_for_collision(e_proj, player):
                    if player.parry_timer > 0:
                        # Espejo de Aporía: refleja el proyectil enemigo como hechizo del jugador al x2.5 de daño!
                        ref_tx = player.center_x - e_proj.change_x * 60
                        ref_ty = player.center_y - e_proj.change_y * 60
                        ref_dmg = max(32, int(round(e_proj.damage * 2.5)))
                        self.spell_list.append(
                            Spell(player.center_x, player.center_y, ref_tx, ref_ty, SPELL_SPEED * 1.3, (245, 165, 255), ref_dmg, player.element, size=24)
                        )
                        audio.play_sfx("special", volume=0.55)
                        self.vfx.ring_burst(player.center_x, player.center_y, (245, 165, 255), count=14, speed=165, size=11)
                        self.vfx.spawn_text("¡PARRY x2.5!", player.center_x, player.top + 14, (245, 185, 255), 12, lifetime=0.85)
                        e_proj.remove_from_sprite_lists()
                        break
                    self._damage_player(player, e_proj.damage)
                    e_proj.remove_from_sprite_lists()
                    break

        # Colisiones de jugadores con trampas
        for player in self.player_list:
            if not player.is_alive:
                continue
            if arcade.check_for_collision_with_list(player, self.crusher_list):
                player.invuln_timer = 0
                self._damage_player(player, 9999, shake=9.0, source="crusher")
                continue
            hit_arrows = arcade.check_for_collision_with_list(player, self.trap_projectile_list)
            if hit_arrows:
                self._damage_player(player, hit_arrows[0].damage)
                hit_arrows[0].remove_from_sprite_lists()
            hit_fb = arcade.check_for_collision_with_list(player, self.fireball_list)
            if hit_fb:
                self._damage_player(player, hit_fb[0].damage, burst_color=arcade.color.ORANGE, shake=6.0)
            for fbar in self.firebar_list:
                if fbar.hits_player(player):
                    self._damage_player(player, fbar.damage, burst_color=arcade.color.ORANGE, shake=6.0)
                    break

        # Enemigos con IA táctica y arquetipos avanzados
        for enemy, engine in list(self.enemy_physics):
            if enemy not in self.enemy_list:
                continue
            if enemy.update_status(enemy_dt):
                self._handle_enemy_death(enemy, room)
                continue
            target = self._get_nearest_alive_player(enemy.center_x, enemy.center_y)
            if target:
                enemy.chase_or_tactics(
                    target.center_x,
                    target.center_y,
                    room.wall_list,
                    self.enemy_projectile_list,
                    room=room,
                    spell_list=self.spell_list,
                    delta_time=enemy_dt,
                    players=self.player_list,
                    vfx=self.vfx,
                    damage_callback=self._damage_player,
                    all_enemies=self.enemy_list,
                )
            if enemy.hp <= 0:
                if getattr(enemy, "exploded", False):
                    audio.play_sfx("explosion", volume=0.65)
                self._handle_enemy_death(enemy, room)
                continue
            if hasattr(enemy, "pop_pending_spawns"):
                for spawned in enemy.pop_pending_spawns(room=room):
                    self.enemy_list.append(spawned)
                    self.enemy_physics.append((spawned, arcade.PhysicsEngineSimple(spawned, room.wall_list)))
            if enemy_time_scale < 1.0:
                enemy.change_x *= enemy_time_scale
                enemy.change_y *= enemy_time_scale
            engine.update()

        for player in self.player_list:
            if not player.is_alive:
                continue
            hit_enemies_touch = arcade.check_for_collision_with_list(player, self.enemy_list)
            for touched in hit_enemies_touch:
                if touched.contact_damage > 0:
                    self._damage_player(player, touched.contact_damage)
                    break

        # Colisiones de hechizos de los jugadores
        for spell in list(self.spell_list):
            hit_enemies = arcade.check_for_collision_with_list(spell, self.enemy_list)

            if hit_enemies:
                for enemy in hit_enemies:
                    if spell.is_melee:
                        if enemy in spell.hit_targets:
                            continue
                        spell.hit_targets.add(enemy)
                    elif getattr(enemy, "is_reflecting_spells", False):
                        # Escudo Espejo del Centinela: refleja el proyectil de vuelta al jugador!
                        ref_tx = spell.center_x - spell.change_x * 45
                        ref_ty = spell.center_y - spell.change_y * 45
                        self.enemy_projectile_list.append(
                            EnemyProjectile(
                                enemy.center_x,
                                enemy.center_y,
                                ref_tx,
                                ref_ty,
                                speed=max(4.6, enemy.proj_speed * 1.25),
                                damage=max(12, enemy.proj_damage),
                                size=24,
                                kind="mirror",
                            )
                        )
                        audio.play_sfx("hit", volume=0.35)
                        self.vfx.ring_burst(enemy.center_x, enemy.center_y, (245, 155, 255), count=10, speed=140, size=9)
                        self.vfx.spawn_text("¡REFLEJADO!", enemy.center_x, enemy.top + 14, (245, 175, 255), 11, lifetime=0.8)
                        break
                    died = enemy.apply_element_hit(spell.element, spell.damage)
                    kb = 22 if spell.is_melee else 10
                    enemy.apply_knockback(spell.center_x, spell.center_y, kb, room.wall_list)
                    if enemy.last_damage_taken == 0 and enemy.last_reaction_triggered:
                        audio.play_sfx("hit", volume=0.3)
                        self.vfx.burst(enemy.center_x, enemy.center_y, (245, 165, 255), count=8, speed=120)
                        self.vfx.spawn_text(enemy.last_reaction_triggered, enemy.center_x, enemy.top + 12, (245, 175, 255), 12)
                    elif enemy.last_reaction_triggered:
                        audio.play_sfx("reaction", volume=0.58)
                        self.vfx.ring_burst(enemy.center_x, enemy.center_y, arcade.color.GOLD, count=14, speed=170)
                        self.vfx.spawn_text(f"-{enemy.last_damage_taken} {enemy.last_reaction_triggered}", enemy.center_x, enemy.top + 10, arcade.color.GOLD, 13)
                        self.vfx.add_shake(4.5, 0.15)
                    else:
                        audio.play_sfx("hit", volume=0.4)
                        self.vfx.burst(enemy.center_x, enemy.center_y, spell.spell_color, count=7, speed=110, size=10)
                        if getattr(spell, "is_crit", False):
                            self.vfx.spawn_text(f"-{enemy.last_damage_taken} ¡CRÍTICO!", enemy.center_x, enemy.top + 10, arcade.color.GOLD, 13)
                        else:
                            self.vfx.spawn_text(f"-{enemy.last_damage_taken}", enemy.center_x, enemy.top + 8, arcade.color.WHITE, 11)
                    if died:
                        audio.play_sfx("enemy_death", volume=0.45)
                        self.vfx.burst(enemy.center_x, enemy.center_y, arcade.color.CRIMSON, count=16, speed=165, size=14)
                        self._handle_enemy_death(enemy, room)
                if not spell.is_melee:
                    spell.remove_from_sprite_lists()
                    continue

            if self.boss_encounter:
                hit_bosses = arcade.check_for_collision_with_list(spell, self.boss_encounter.boss_list)
                if hit_bosses:
                    for target in hit_bosses:
                        if spell.is_melee:
                            if target in spell.hit_targets:
                                continue
                            spell.hit_targets.add(target)
                        _, dealt, blocked = self.boss_encounter.try_damage_boss(
                            spell.element, spell.damage, hit_sprite=target, vfx=self.vfx
                        )
                        if blocked:
                            block_txt = getattr(self.boss_encounter, "last_block_label", "¡INMUNE!")
                            audio.play_sfx("hit", volume=0.25)
                            self.vfx.burst(spell.center_x, spell.center_y, arcade.color.CYAN, count=6, speed=95, size=9)
                            self.vfx.spawn_text(block_txt, spell.center_x, spell.center_y + 14, arcade.color.GOLD if block_txt != "¡INMUNE!" else arcade.color.CYAN, 11)
                        elif getattr(target, "last_reaction_triggered", ""):
                            audio.play_sfx("reaction", volume=0.6)
                            self.vfx.ring_burst(spell.center_x, spell.center_y, arcade.color.GOLD, count=16, speed=180)
                            self.vfx.spawn_text(f"-{dealt} {target.last_reaction_triggered}", spell.center_x, spell.center_y + 16, arcade.color.GOLD, 14)
                            self.vfx.add_shake(5.0, 0.18)
                        else:
                            audio.play_sfx("hit", volume=0.4)
                            self.vfx.burst(spell.center_x, spell.center_y, spell.spell_color, count=8, speed=120, size=11)
                            self.vfx.spawn_text(f"-{dealt}", spell.center_x, spell.center_y + 12, arcade.color.YELLOW, 12)
                        if not spell.is_melee:
                            break
                    if not spell.is_melee:
                        spell.remove_from_sprite_lists()
                        continue

                hit_tents = arcade.check_for_collision_with_list(spell, self.boss_encounter.tentacle_list)
                if hit_tents:
                    for t in hit_tents:
                        if spell.is_melee:
                            if t in spell.hit_targets:
                                continue
                            spell.hit_targets.add(t)
                        died = t.apply_element_hit(spell.element, spell.damage)
                        audio.play_sfx("hit", volume=0.35)
                        self.vfx.burst(t.center_x, t.center_y, arcade.color.DODGER_BLUE, count=8, speed=120)
                        if died:
                            audio.play_sfx("enemy_death", volume=0.4)
                            t.remove_from_sprite_lists()
                    if not spell.is_melee:
                        spell.remove_from_sprite_lists()
                        continue

            if not spell.is_melee:
                # Comprobar colisión de muro sobre el núcleo central del hechizo (evita que la esfera de fuego
                # grande de Tabula se destruya al disparar pegado a una pared o pilar!)
                hit_wall_cell = (
                    room._to_cell(spell.center_x, spell.center_y) in room.blocked_cells
                    or spell.center_x < TILE_SIZE or spell.center_x > room.pixel_width - TILE_SIZE
                    or spell.center_y < TILE_SIZE or spell.center_y > room.pixel_height - TILE_SIZE
                )
                if hit_wall_cell:
                    self.vfx.burst(spell.center_x, spell.center_y, spell.spell_color, count=5, speed=85, size=8, lifetime=0.22)
                    spell.remove_from_sprite_lists()

        # Desbloquear puertas y cofre en salas normales + bolsa de oro por limpiar sala de combate
        if not room.cleared and not room.is_boss_room and len(self.enemy_list) == 0:
            room.unlock_doors()
            audio.play_sfx("door_unlock", volume=0.55)
            if room.room_type == "normal":
                is_large = room.grid_cols > 20 or room.grid_rows > 11
                clear_gold = 10 + 3 * max(0, self.stage - 1) + (6 if is_large else 0)
                self._grant_team_gold(clear_gold)
            if room.chest and room.chest.state == "closed":
                self.reward_banner.show("¡Sala limpia! El cofre del tesoro se ha desbloqueado", duration=2.2, color=arcade.color.LIME_GREEN)

        # Abrir cofre al tocarlo directamente (además de E / X)
        if room.chest and room.chest.state == "closed":
            for player in self.player_list:
                if player.is_alive and arcade.check_for_collision(player, room.chest):
                    self._open_room_chest(room)
                    break

        # Recoger Fragmento de Alma liberado en el Laberinto del Olvido
        if room.soul_fragment and room.soul_fragment.try_collect(self.player_list):
            if self.oblivion_labyrinth is not None:
                self.oblivion_labyrinth.souls_collected += 1
                col = self.oblivion_labyrinth.souls_collected
                tot = self.oblivion_labyrinth.total_souls
            else:
                col, tot = 1, OblivionLabyrinth.TOTAL_SOULS
            audio.play_sfx("victory" if col >= tot else "chest_open", volume=0.65)
            self.vfx.ring_burst(room.soul_fragment.center_x, room.soul_fragment.center_y, (130, 235, 255), count=22, speed=180, size=14)
            self.vfx.spawn_text(f"¡ALMA {col}/{tot}!", room.soul_fragment.center_x, room.soul_fragment.center_y + 22, (140, 240, 255), 14, lifetime=1.3)
            if col >= tot:
                self.reward_banner.show(
                    f"¡TODOS LOS FRAGMENTOS RECUPERADOS ({col}/{tot})! Regresa por la Grieta con Mnemosiel",
                    duration=4.5,
                    color=arcade.color.LIME_GREEN,
                )
            else:
                self.reward_banner.show(
                    f"¡Fragmento de Alma recuperado! ({col}/{tot}) — Sigue explorando el Laberinto del Olvido",
                    duration=3.0,
                    color=(135, 235, 255),
                )

        # Cruzar puerta (también permite retirarse por el Sur de la sala de Tabula si aún es inmortal)
        can_retreat_from_immortal_tabula = (
            room.is_boss_room
            and self.stage >= TOTAL_CAMPAIGN_STAGES
            and not self.memory_orbs_unlocked
        )
        if room.cleared or can_retreat_from_immortal_tabula:
            for player in self.player_list:
                if not player.is_alive:
                    continue
                hit_doors = arcade.check_for_collision_with_list(player, room.door_triggers)
                if hit_doors:
                    direction = hit_doors[0].direction
                    if (not room.cleared) and direction != "S":
                        continue
                    if self.dungeon.move_to(direction):
                        self._load_current_room(entered_from=direction)
                        break

        if self.server is not None:
            self._net_broadcast_timer += delta_time
            if self._net_broadcast_timer >= 1 / 30:
                self._net_broadcast_timer = 0.0
                self._broadcast_snapshot()

        self._enforce_test_mode_immortality()
        for p in self.player_list:
            if getattr(p, "pending_ash_ring_blast", False):
                self._trigger_ash_ring_blast(p)

    def on_mouse_motion(self, x, y, dx, dy):
        self.mouse_x = x
        self.mouse_y = y

    def on_key_press(self, key, modifiers):
        if self.mnemosiel_dialogue.is_open:
            if key in (arcade.key.A, arcade.key.LEFT, arcade.key.BACKSPACE):
                self.mnemosiel_dialogue.prev_page()
                self.keys_pressed.clear()
            elif key in (arcade.key.E, arcade.key.ENTER, arcade.key.SPACE, arcade.key.D, arcade.key.RIGHT):
                act = self.mnemosiel_dialogue.advance()
                self._handle_mnemosiel_action(act)
                self.keys_pressed.clear()
            elif key == arcade.key.ESCAPE:
                act = self.mnemosiel_dialogue.close_immediate()
                self._handle_mnemosiel_action(act)
                self.keys_pressed.clear()
            return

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

        if key == arcade.key.ESCAPE:
            self.window.show_view(PauseView(self))
            return
        if key == controls.get("special_p1"):
            wx, wy = self._screen_to_world(self.mouse_x, self.mouse_y)
            self._use_special_ability(self.player_list[0], wx, wy)
        elif key == controls.get("relic_p1"):
            wx, wy = self._screen_to_world(self.mouse_x, self.mouse_y)
            self._use_active_relic(self.player_list[0], wx, wy)
        elif key == controls.get("interact_p1"):
            self._try_interact(trigger_player=self.player_list[0])
        elif key == controls.get("potion_p1"):
            self._use_player_potion(self.player_list[0])
        elif key == arcade.key.RSHIFT:
            p2 = next((p for p in self.player_list if p.input_type == "kb2"), self.player_list[0])
            self._try_interact(trigger_player=p2)
        elif key == arcade.key.M:
            muted = audio.toggle_mute()
            self.reward_banner.show(
                "Audio silenciado (M)" if muted else "Audio activado (M)",
                duration=1.6,
                color=arcade.color.LIGHT_GRAY if muted else arcade.color.LIME_GREEN,
            )
        elif self.test_mode and key in (arcade.key.H, arcade.key.F1):
            self._test_full_heal()
        elif self.test_mode and key == arcade.key.B:
            self._test_jump_miniboss()
        elif self.test_mode and key == arcade.key.R:
            self._test_spawn_next_relic()
        elif self.test_mode and key == arcade.key.U:
            self._handle_mnemosiel_action("unlock_orbs")
        elif self.test_mode and arcade.key.KEY_1 <= key <= arcade.key.KEY_7:
            self._test_jump_stage(key - arcade.key.KEY_1 + 1)

        for player in self.player_list:
            if player.input_type == "kb2":
                if key == arcade.key.J:
                    self._shoot_spell(player, player.center_x + player.aim_dx * 100, player.center_y + player.aim_dy * 100)
                elif key == arcade.key.K:
                    self._use_special_ability(player, player.center_x + player.aim_dx * 100, player.center_y + player.aim_dy * 100)
                elif key == controls.get("relic_p2"):
                    self._use_active_relic(player, player.center_x + player.aim_dx * 100, player.center_y + player.aim_dy * 100)
                elif key == arcade.key.L:
                    self._use_player_potion(player)

    def on_key_release(self, key, modifiers):
        self.keys_pressed.discard(key)

    def on_mouse_press(self, x, y, button, modifiers):
        if self.mnemosiel_dialogue.is_open:
            if button == arcade.MOUSE_BUTTON_RIGHT:
                self.mnemosiel_dialogue.prev_page()
            else:
                act = self.mnemosiel_dialogue.advance()
                self._handle_mnemosiel_action(act)
            return
        if self.stage_welcome.is_active:
            self.stage_welcome.dismiss()
            return
        if self.lore_plaque_overlay.is_open:
            self.lore_plaque_overlay.close()
            return
        p1 = self.player_list[0]
        wx, wy = self._screen_to_world(x, y)
        if button == arcade.MOUSE_BUTTON_LEFT:
            self._shoot_spell(p1, wx, wy)
        elif button == arcade.MOUSE_BUTTON_RIGHT:
            self._use_special_ability(p1, wx, wy)


class AngelDungeonWindow(arcade.Window):
    """Ventana principal con Pantalla Completa [F11 / Alt+Enter] y escalado 16:9 nítido para TV."""

    LOGICAL_PROJ = LRBT(-SCREEN_WIDTH / 2.0, SCREEN_WIDTH / 2.0, -SCREEN_HEIGHT / 2.0, SCREEN_HEIGHT / 2.0)

    def __init__(self, width: int = SCREEN_WIDTH, height: int = SCREEN_HEIGHT, title: str = SCREEN_TITLE, **kwargs):
        super().__init__(width, height, title, resizable=True, **kwargs)
        self.viewport_rect = LBWH(0, 0, width, height)
        self.logical_ui_camera = arcade.camera.Camera2D(
            viewport=self.viewport_rect,
            projection=self.LOGICAL_PROJ,
            position=(SCREEN_WIDTH / 2.0, SCREEN_HEIGHT / 2.0),
            window=self,
        )
        self._recompute_viewport(width, height)

    def _recompute_viewport(self, width: int, height: int):
        w = max(1, int(width))
        h = max(1, int(height))
        target_aspect = SCREEN_WIDTH / SCREEN_HEIGHT
        cur_aspect = w / h
        if cur_aspect >= target_aspect:
            vh = h
            vw = int(round(h * target_aspect))
        else:
            vw = w
            vh = int(round(w / target_aspect))
        vx = (w - vw) // 2
        vy = (h - vh) // 2
        self.viewport_rect = LBWH(vx, vy, max(1, vw), max(1, vh))
        self.logical_ui_camera.viewport = self.viewport_rect
        self.logical_ui_camera.projection = self.LOGICAL_PROJ

    def apply_viewport_to_camera(self, cam: arcade.camera.Camera2D):
        cam.viewport = self.viewport_rect
        cam.projection = self.LOGICAL_PROJ

    def toggle_fullscreen(self):
        self.set_fullscreen(not self.fullscreen)
        self._recompute_viewport(self.width, self.height)

    def on_resize(self, width: int, height: int):
        super().on_resize(width, height)
        self._recompute_viewport(width, height)

    def _to_logical_xy(self, x: float, y: float) -> tuple[float, float]:
        vx = self.viewport_rect.left
        vy = self.viewport_rect.bottom
        vw = max(1.0, self.viewport_rect.width)
        vh = max(1.0, self.viewport_rect.height)
        lx = ((x - vx) / vw) * SCREEN_WIDTH
        ly = ((y - vy) / vh) * SCREEN_HEIGHT
        return max(0.0, min(float(SCREEN_WIDTH), lx)), max(0.0, min(float(SCREEN_HEIGHT), ly))

    def on_draw(self):
        # Limpiar toda la ventana en negro (bandas limpias si la pantalla no es 16:9) y activar proyección lógica 960x540
        self.ctx.viewport = (0, 0, max(1, self.width), max(1, self.height))
        self.clear(color=(0, 0, 0, 255))
        self.logical_ui_camera.position = (SCREEN_WIDTH / 2.0, SCREEN_HEIGHT / 2.0)
        self.logical_ui_camera.use()
        super().on_draw()

    def on_key_press(self, symbol: int, modifiers: int):
        if symbol == arcade.key.F11 or (symbol == arcade.key.ENTER and (modifiers & arcade.key.MOD_ALT)):
            self.toggle_fullscreen()
            return
        super().on_key_press(symbol, modifiers)

    def on_mouse_motion(self, x: int, y: int, dx: int, dy: int):
        lx, ly = self._to_logical_xy(x, y)
        super().on_mouse_motion(lx, ly, dx, dy)

    def on_mouse_press(self, x: int, y: int, button: int, modifiers: int):
        lx, ly = self._to_logical_xy(x, y)
        super().on_mouse_press(lx, ly, button, modifiers)


def main():
    parser = argparse.ArgumentParser(description="Angel Dungeon — La Tumba de Tabula")
    parser.add_argument("--stage", type=int, default=None, help="Iniciar directamente en el Stage N (1..7) para pruebas.")
    parser.add_argument("--class", dest="player_class", default="fuego", help="Clase inicial al usar --stage (fuego, oscuridad, naturaleza, rayo, caballero).")
    parser.add_argument("--boss-door", action="store_true", help="Aparecer directamente frente a la puerta temática y la placa del jefe.")
    parser.add_argument("--test", "--dev", dest="test_mode", action="store_true", help="Modo prueba: sin muerte, [H] restaura vida al 100%% y [1-7] cambia de stage.")
    args, _unknown = parser.parse_known_args()

    window = AngelDungeonWindow(SCREEN_WIDTH, SCREEN_HEIGHT, SCREEN_TITLE)

    controllers = []
    for ctrl in arcade.get_controllers():
        try:
            ctrl.open()
            controllers.append(ctrl)
        except Exception:
            pass

    if args.stage is not None or args.boss_door or args.test_mode:
        from src.config import CLASS_KEYS
        chosen_el = args.player_class if args.player_class in CLASS_KEYS else "fuego"
        team = [{"id": 1, "element": chosen_el, "input_type": "kb1", "controller": None}]
        gv = GameView(
            team,
            controllers,
            initial_stage=max(1, args.stage or 1),
            start_at_boss_door=bool(args.boss_door),
            test_mode=bool(args.test_mode),
        )
        gv.setup()
        window.show_view(gv)
    else:
        window.show_view(MainMenuView(controllers))
    arcade.run()


if __name__ == "__main__":
    main()